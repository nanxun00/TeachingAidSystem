"""grading_ai 的评分建议测试。

全部使用合成作答；不调用模型、不访问数据库或网络。
"""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.modules.grading_ai.schemas import GradingRequest, HitLevel, RubricItem
from app.modules.grading_ai.service import GradingAIService

_NOW = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)


def _rubric() -> list[RubricItem]:
    return [
        RubricItem(item_id="r1", description="说明后进先出", max_score=4.0,
                   keywords=["后进先出", "LIFO"], match_mode="ANY"),
        RubricItem(item_id="r2", description="说明只在栈顶操作", max_score=3.0,
                   keywords=["栈顶"]),
        RubricItem(item_id="r3", description="举出应用场景", max_score=3.0,
                   keywords=["函数调用", "括号匹配"]),
    ]


def _request(answer: str, rubric: list[RubricItem] | None = None,
             max_score: float = 10.0) -> GradingRequest:
    return GradingRequest(
        submission_id="sub-001",
        question_id="q-001",
        course_id="course-ds-2024",
        student_answer=answer,
        rubric=rubric or _rubric(),
        max_score=max_score,
    )


def _service(writer=None) -> GradingAIService:
    return GradingAIService(writer, now=lambda: _NOW)


def test_full_answer_gets_full_marks() -> None:
    answer = "栈遵循后进先出（LIFO）原则，插入和删除都只在栈顶进行，常见应用有函数调用和括号匹配。"
    suggestion = _service().suggest(_request(answer))

    assert suggestion.suggested_score == 10.0
    assert suggestion.confidence == 1.0
    assert suggestion.needs_human_review is False
    assert all(item.hit is HitLevel.FULL for item in suggestion.criterion_results)


def test_partial_answer_scores_by_keyword_ratio() -> None:
    suggestion = _service().suggest(_request("栈是后进先出的，但我说不清在哪里操作。"))

    assert suggestion.suggested_score == 4.0
    hits = {item.item_id: item.hit for item in suggestion.criterion_results}
    assert hits["r1"] is HitLevel.FULL
    assert hits["r2"] is HitLevel.MISS


def test_no_keyword_matched_scores_zero() -> None:
    suggestion = _service().suggest(_request("这是一道我觉得很难的题，我不太会。"))

    assert suggestion.suggested_score == 0.0
    assert suggestion.confidence == 0.6  # 判定可靠，但学生确实没答到
    assert suggestion.needs_human_review is False


def test_empty_answer_requires_review() -> None:
    suggestion = _service().suggest(_request("   "))

    assert suggestion.suggested_score == 0.0
    assert suggestion.confidence == 0.0
    assert suggestion.needs_human_review is True
    assert any("为空" in reason for reason in suggestion.review_reasons)


def test_unjudged_item_requires_review() -> None:
    rubric = [
        RubricItem(item_id="r1", description="说明后进先出", max_score=6.0,
                   keywords=["后进先出"]),
        RubricItem(item_id="r2", description="表达是否清晰", max_score=4.0),
    ]
    suggestion = _service().suggest(_request("栈是后进先出的。", rubric=rubric))

    hits = {item.item_id: item.hit for item in suggestion.criterion_results}
    assert hits["r2"] is HitLevel.UNJUDGED
    assert suggestion.needs_human_review is True
    assert any("无法自动判定" in reason for reason in suggestion.review_reasons)


def test_rubric_total_cannot_exceed_max_score() -> None:
    with pytest.raises(ValidationError):
        _request("任意作答", max_score=5.0)  # 评分点合计 10 分，超过满分


def test_empty_rubric_is_rejected() -> None:
    with pytest.raises(ValidationError):
        GradingRequest(
            submission_id="sub-001",
            question_id="q-001",
            course_id="course-ds-2024",
            student_answer="栈是后进先出的。",
            rubric=[],
            max_score=10.0,
        )


def test_feedback_writer_is_injected_and_cannot_change_score() -> None:
    seen: list[int] = []

    def writer(request: GradingRequest, results: list) -> str:
        seen.append(len(results))
        return "老师您好，这是模型写的评语。"

    suggestion = _service(writer).suggest(_request("栈是后进先出的。"))

    assert seen == [3]
    assert suggestion.feedback == "老师您好，这是模型写的评语。"
    # 评语由模型写，但分数必须仍来自确定性判定
    assert suggestion.suggested_score == 4.0


def test_normalization_ignores_spaces_and_fullwidth_punctuation() -> None:
    suggestion = _service().suggest(_request("栈是【后进先出】的，数据只在栈顶操作！"))

    hits = {item.item_id: item.hit for item in suggestion.criterion_results}
    assert hits["r1"] is HitLevel.FULL
    assert hits["r2"] is HitLevel.FULL


def test_short_answer_is_flagged() -> None:
    suggestion = _service().suggest(_request("对"))

    assert suggestion.needs_human_review is True
    assert any("过短" in reason for reason in suggestion.review_reasons)


def test_suggested_score_never_exceeds_max_score() -> None:
    rubric = [
        RubricItem(item_id="r1", description="说明后进先出", max_score=5.0,
                   keywords=["后进先出"]),
        RubricItem(item_id="r2", description="说明栈顶", max_score=5.0,
                   keywords=["栈顶"]),
    ]
    suggestion = _service().suggest(_request("后进先出，栈顶", rubric=rubric, max_score=10.0))

    assert suggestion.suggested_score <= suggestion.max_score
    assert suggestion.suggestion_id == "sg-sub-001"
