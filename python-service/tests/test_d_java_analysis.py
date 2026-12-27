"""Synthetic Java student analysis snapshots."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.modules.learning_analytics.java_analysis import StudentAnalysisRequest
from app.schemas.ai_contracts import AnalysisRequest


def attempt(key="r1"):
    return dict(
        recordId=key, paperId="paper", paperName="模拟试卷", ts=1700000000000,
        fullScore=20, earnedScore=5, accuracy=25, correctCount=1, questionCount=2,
        answers=[
            dict(answerId=key + "a", qid="q1", point="栈", pointId="p1", courseId="c",
                 fullScore=5, gotScore=5, correct=True, timeSeconds=12, studentAnswer="private"),
            dict(answerId=key + "b", qid="q2", point="树", pointId="p2", courseId="c",
                 fullScore=15, gotScore=0, correct=False, timeSeconds=30),
        ],
    )


def request(*records):
    return StudentAnalysisRequest.model_validate(dict(
        reportType="analysis", paperScope="all", paperIds=[], paperCount=1,
        testRecords=list(records),
    ))


def test_distinct_rates_and_private_content():
    data = request(attempt())
    report = data.analyze(authorized_course_id="c").report.full
    assert "得分率 25%" in report and "正确率 50.0%" in report
    assert "private" not in report + data.model_dump_json()


def test_repeated_paper_keeps_attempt_ids():
    data = request(attempt(), attempt("r2")).snapshot(authorized_course_id="c")
    assert {row.exam_id for row in data.answer_records} == {"r1", "r2"}


def test_partial_detail_preserves_unknowns():
    record = attempt()
    record["answers"].pop()
    answer = record["answers"][0]
    answer.update(correct=None, gotScore=None)
    del answer["timeSeconds"]
    data = request(record)
    row = data.snapshot(authorized_course_id="c").answer_records[0]
    assert row.is_correct is row.earned_score is row.duration_seconds is None
    assert "明细不完整" in data.analyze(authorized_course_id="c").report.full


def test_reject_duplicate_and_wrong_course():
    with pytest.raises(ValueError, match="重复"):
        request(attempt(), attempt()).snapshot(authorized_course_id="c")
    with pytest.raises(ValueError, match="授权课程"):
        request(attempt()).snapshot(authorized_course_id="other")


def test_example_round_trip_and_public_contract_gap() -> None:
    path = Path(__file__).parent / "fixtures/paper_learning/java_student_analysis.json"
    example = json.loads(path.read_text(encoding="utf8"))
    raw = example["request"]
    obj = StudentAnalysisRequest.model_validate(raw)
    response = obj.analyze(authorized_course_id="c")
    assert json.loads(response.model_dump_json()) == example["response"]
    # Remove this compatibility check once the shared contract accepts the new fields.
    with pytest.raises(ValidationError) as error:
        AnalysisRequest.model_validate(raw)
    assert {e["loc"][-1] for e in error.value.errors()} == {"score"}


def test_unknown_and_explicit_zero_are_different() -> None:
    record = attempt()
    record["answers"][0].update(studentAnswer=None, correct=None, gotScore=None)
    record["answers"][1].update(studentAnswer="", correct=False, gotScore=0)
    text = request(record).analyze(authorized_course_id="c").report.full
    assert "栈共 1 次作答，缺少完整评分" in text
    assert "树共 1 次作答，正确率 0.0%，得分率 0.0%" in text
    assert "部分题目缺少判分" in text


def test_time_order_and_conflicting_summary() -> None:
    later = attempt("later")
    later.update(ts=1800000000000, paperName="补考", correctCount=0, accuracy=50)
    text = request(later, attempt()).analyze(authorized_course_id="c").report.full
    assert text.index("模拟试卷") < text.index("补考")
    assert "汇总与逐题明细不一致" in text and "得分率与分值不一致" in text


def test_no_attempts_or_zero_questions() -> None:
    assert "暂无可分析" in request().analyze(authorized_course_id="c").report.full
    empty = attempt()
    empty.update(answers=[], fullScore=0, earnedScore=0, accuracy=0, correctCount=0, questionCount=0)
    text = request(empty).analyze(authorized_course_id="c").report.full
    assert "正确率 暂无" in text and "得分率 暂无" in text


def test_reject_broken_scope_or_details() -> None:
    data = request(attempt())
    data.paper_scope = "papers"
    with pytest.raises(ValueError, match="试卷范围"):
        data.snapshot(authorized_course_id="c")
    record = attempt()
    record["answers"][1]["answerId"] = record["answers"][0]["answerId"]
    with pytest.raises(ValueError, match="unique"):
        request(record).snapshot(authorized_course_id="c")
    invalid = attempt()
    invalid["answers"][0]["gotScore"] = 6
    with pytest.raises(ValidationError):
        request(invalid).snapshot(authorized_course_id="c")
