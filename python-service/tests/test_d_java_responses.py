"""Exercise both Java response shapes with versioned synthetic examples."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.modules.learning_analytics.java_snapshot import (
    AnswerFacts, from_test_records, student_response,
)
from app.modules.learning_analytics.service import LearningService
from app.modules.paper_generation.java_snapshot import generate_java_response
from app.modules.paper_generation.schemas import PaperConstraint
from app.schemas.ai_contracts import AnalysisRequest, GenerateRequest


ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "tests/fixtures/paper_learning"


def request_body(name: str) -> dict:
    examples = json.loads((ROOT / "docs/fixtures/contracts.json").read_text(encoding="utf8"))
    return next(case["request"] for case in examples["cases"] if case["name"] == name)


def paper(body: dict, **changes) -> dict:
    rule = PaperConstraint.model_validate({
        "courseId": "demo", "totalScore": 5, "questionCountByType": {"single": 1},
        **changes,
    })
    return generate_java_response(
        GenerateRequest.model_validate(body), rule, authorized_course_id="demo",
        points_by_question={"q-demo-stack": ("stack",)},
    ).model_dump(mode="json")


def test_paper_success_and_fallback() -> None:
    raw = request_body("paper_generate")
    examples = json.loads((SAMPLES / "java_responses.json").read_text(encoding="utf8"))
    assert paper(raw) == examples["paper"]
    assert paper(dict(raw, questionBank=[])) == examples["noPaper"]
    assert paper(raw, totalScore=6) == examples["noPaper"]
    assert paper(raw, requiredKnowledgePointIds=["unknown"]) == examples["noPaper"]
    assert paper(raw, questionCountByType={"single": 2}) == examples["noPaper"]


@pytest.mark.parametrize("change", [
    {"counts": {"single": True}}, {"counts": {"single": 2}}, {"total": 8},
])
def test_inconsistent_java_constraints(change: dict) -> None:
    with pytest.raises(ValueError):
        paper({**request_body("paper_generate"), **change})


def test_invalid_bank_and_multiple_drafts() -> None:
    raw = request_body("paper_generate")
    with pytest.raises(ValueError, match="单套"):
        paper(raw, variants=2)
    with pytest.raises(ValueError, match="ID"):
        paper(dict(raw, questionBank=raw["questionBank"] * 2))


def analysis(raw: dict, **extra):
    fact = AnswerFacts.model_validate(dict({
        "courseId": "demo", "answerRecordId": "r1", "examId": "exam",
        "knowledgePointIds": ["stack"],
    }, **extra))
    data = from_test_records(
        AnalysisRequest.model_validate(raw), authorized_course_id="demo",
        facts={("p-demo", 1795996800000, "q-demo-stack"): fact},
    )
    return LearningService().analyze(data)


def test_java_report_and_absent_scores() -> None:
    raw = request_body("analysis")
    args = dict(authorized_course_id="demo", point_names={"stack": "栈"})
    examples = json.loads((SAMPLES / "java_responses.json").read_text(encoding="utf8"))
    report = analysis(raw, earnedScore=5, maxScore=5)
    assert student_response(report, **args).model_dump() == examples["analysis"]
    missing = analysis(raw)
    assert missing.mastery_items[0].score_rate is None
    assert not missing.weaknesses
    assert "缺少完整评分" in student_response(missing, **args).report.full
    empty = analysis(dict(raw, testRecords=[], paperCount=0))
    assert student_response(empty, **args).model_dump() == examples["noRecords"]
    with pytest.raises(ValueError):
        student_response(report.model_copy(update={"scope": "CLASS"}), **args)
    with pytest.raises(ValueError):
        student_response(report, **{**args, "authorized_course_id": "other"})


def test_record_scope_and_ambiguity() -> None:
    raw = request_body("analysis")
    with pytest.raises(ValueError, match="超出"):
        analysis(dict(raw, paperIds=["other"]))
    with pytest.raises(ValueError, match="同课程"):
        analysis(raw, courseId="other")
    with pytest.raises(ValidationError):
        analysis(raw, earnedScore=6, maxScore=5)
    with pytest.raises(ValidationError):
        analysis(dict(raw, testRecords=raw["testRecords"] * 2))
