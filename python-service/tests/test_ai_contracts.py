"""以合成快照回归五组 Java 对接 DTO 的报文形状及边界。"""

import json
from pathlib import Path

import pytest
from pydantic import BaseModel, JsonValue, ValidationError

from app.schemas.ai_contracts import (
    AnalysisRequest, AnalysisResponse, GenerateRequest, GenerateResponse, GraphRequest, GraphResponse,
    JavaPayload, MaterialRequest, MaterialResponse, ParseRequest, ParseResponse,
)


class Sample(BaseModel):
    method: str
    path: str
    name: str
    request: dict[str, JsonValue]
    expected_example: dict[str, JsonValue]


@pytest.fixture(scope="module")
def samples() -> dict[str, Sample]:
    fixture = Path(__file__).resolve().parents[1] / "docs/fixtures/contracts.json"
    content = json.loads(fixture.read_text(encoding="utf-8"))
    rows = [Sample.model_validate(row) for row in content["cases"]]
    by_path = {row.path: row for row in rows}
    assert len(rows) == len(by_path) == 5
    return by_path


@pytest.mark.parametrize(
    ("path", "request_model", "response_model"),
    [
        ("/analysis", AnalysisRequest, AnalysisResponse),
        ("/paper/generate", GenerateRequest, GenerateResponse),
        ("/paper/parse", ParseRequest, ParseResponse),
        ("/material/parse", MaterialRequest, MaterialResponse),
        ("/graph/summarize", GraphRequest, GraphResponse),
    ],
)
def test_example_round_trip(
    samples: dict[str, Sample],
    path: str,
    request_model: type[JavaPayload],
    response_model: type[JavaPayload],
) -> None:
    sample = samples[path]
    assert sample.method == "POST"
    for model, payload in ((request_model, sample.request), (response_model, sample.expected_example)):
        restored = model.model_validate(payload).model_dump(mode="json", exclude_unset=True)
        assert restored == payload


def test_empty_snapshots() -> None:
    request = AnalysisRequest.model_validate({
        "reportType": "report", "paperScope": "all", "paperIds": [], "paperCount": 0, "testRecords": [],
    })
    assert request.test_records == []
    parsed = ParseResponse.model_validate({
        "questions": [], "confidences": [], "rawText": "", "warnings": ["待审核"],
    })
    assert parsed.questions == []


def test_paper_selection_stays_in_request_bank(samples: dict[str, Sample]) -> None:
    sample = samples["/paper/generate"]
    request = GenerateRequest.model_validate(sample.request)
    GenerateResponse.model_validate(sample.expected_example).validate_against(request)
    with pytest.raises(ValidationError, match="重复"):
        GenerateResponse.model_validate({"questionIds": ["q1", "q1"]})
    with pytest.raises(ValueError, match="候选题库"):
        GenerateResponse.model_validate({"questionIds": ["outside"]}).validate_against(request)


def test_confidence_count_matches_parsed_questions(samples: dict[str, Sample]) -> None:
    sample = samples["/paper/parse"]
    parsed = ParseResponse.model_validate(sample.expected_example)
    assert parsed.raw_text == ParseRequest.model_validate(sample.request).text
    with pytest.raises(ValidationError, match="逐项对齐"):
        ParseResponse.model_validate({**sample.expected_example, "confidences": []})


def test_summary_ids_exist_in_request(samples: dict[str, Sample]) -> None:
    sample = samples["/graph/summarize"]
    request = GraphRequest.model_validate(sample.request)
    response = GraphResponse.model_validate(sample.expected_example)
    response.validate_against(request)
    with pytest.raises(ValueError, match="节点 ID"):
        response.validate_against(GraphRequest.model_validate({"nodes": []}))


def test_explicit_null_and_absent_total(samples: dict[str, Sample]) -> None:
    payload = dict(samples["/paper/generate"].request)
    assert GenerateRequest.model_validate(payload).model_dump(exclude_unset=True)["total"] is None
    del payload["total"]
    assert "total" not in GenerateRequest.model_validate(payload).model_dump(exclude_unset=True)


@pytest.mark.parametrize(("model", "payload", "field"), [
    (MaterialRequest, {}, "content"),
    (MaterialRequest, {"content": None}, "content"),
    (ParseRequest, {"text": "", "defaultPoint": "", "inferMeta": "true"}, "inferMeta"),
    (GraphRequest, {"nodes": {}}, "nodes"),
    (AnalysisResponse, {"full": "文本"}, "report"),
    (GenerateResponse, {"data": {"questionIds": []}}, "questionIds"),
])
def test_invalid_or_noncanonical_shape(
    model: type[JavaPayload], payload: dict[str, JsonValue], field: str,
) -> None:
    with pytest.raises(ValidationError) as error:
        model.model_validate(payload)
    assert (field,) in [item["loc"] for item in error.value.errors()]


def test_course_node_without_parent_or_enrichment_fields() -> None:
    payload = {"nodes": [{"id": "course-demo", "name": "示例课", "type": "course", "materials": 0}]}
    parsed = GraphRequest.model_validate(payload)
    assert parsed.model_dump(exclude_unset=True) == payload
