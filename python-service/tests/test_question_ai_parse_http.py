"""C1 `/paper/parse` 的 HTTP 层：契约直出、校验和请求追踪。"""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

SAMPLE = {
    "text": "1. 栈的访问原则是什么？ A. 后进先出 B. 先进先出 答案：A",
    "defaultPoint": "栈",
    "inferMeta": True,
}


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app(), raise_server_exceptions=False)


def test_post_paper_parse_returns_contract_response(client: TestClient) -> None:
    response = client.post("/paper/parse", json=SAMPLE, headers={"X-Request-ID": "parse-http-01"})

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"questions", "confidences", "warnings", "rawText"}
    assert body["questions"] == [{
        "type": "single",
        "stem": "栈的访问原则是什么？",
        "options": ["后进先出", "先进先出"],
        "answer": "A",
        "point": "栈",
        "score": 5,
    }]
    assert len(body["confidences"]) == 1
    assert body["rawText"] == SAMPLE["text"]
    assert response.headers["x-request-id"] == "parse-http-01"


@pytest.mark.parametrize("patch", [
    {"text": None},
    {"defaultPoint": None},
    {"defaultPoint": 5},
    {"inferMeta": None},
    {"inferMeta": "true"},
    {"text": 123},
])
def test_missing_or_invalid_contract_fields_return_422(
    client: TestClient, patch: dict,
) -> None:
    payload = dict(SAMPLE)
    payload.update(patch)
    response = client.post("/paper/parse", json=payload)

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert "PRIVATE" not in response.text


def test_unknown_extra_field_is_ignored_by_existing_payload_model(client: TestClient) -> None:
    payload = dict(SAMPLE, unknown="private")
    response = client.post("/paper/parse", json=payload)
    assert response.status_code == 200
    assert response.json()["questions"][0]["stem"] == "栈的访问原则是什么？"


def test_missing_fields_return_422(client: TestClient) -> None:
    for key in ("text", "defaultPoint", "inferMeta"):
        payload = dict(SAMPLE)
        payload.pop(key)
        response = client.post("/paper/parse", json=payload)
        assert response.status_code == 422 and response.json()["code"] == "VALIDATION_ERROR"


def test_empty_text_is_a_business_warning_not_an_http_error(client: TestClient) -> None:
    response = client.post(
        "/paper/parse",
        json={"text": "   ", "defaultPoint": "", "inferMeta": False},
    )

    assert response.status_code == 200
    assert response.json() == {
        "questions": [],
        "confidences": [],
        "warnings": ["文本为空，未解析到题目"],
        "rawText": "   ",
    }


def test_openapi_declares_paper_parse(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    assert "/paper/parse" in paths
    operation = paths["/paper/parse"]["post"]
    assert {"200", "4XX", "422", "5XX", "500"} <= set(operation["responses"])
    assert operation["requestBody"]["content"]["application/json"]["schema"]["$ref"].endswith(
        "/ParseRequest"
    )
