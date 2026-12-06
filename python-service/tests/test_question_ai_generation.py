"""Mock 出题器与 QuestionAIService 的联调测试。

覆盖四种客观题型：生成出来的草稿必须能通过确定性校验并被判定为待审核。
"""

from datetime import UTC, datetime

import pytest

from app.contracts.resources import RetrievalEvidence, SourceLocator
from app.modules.question_ai.mock_generation import MockQuestionGenerator
from app.modules.question_ai.schemas import (
    DraftStatus,
    GenerationRequest,
    KnowledgePointStatus,
    KnowledgePointTag,
    QuestionType,
)
from app.modules.question_ai.service import QuestionAIService

_NOW = datetime(2026, 12, 6, 9, 0, tzinfo=UTC)


def _evidence() -> RetrievalEvidence:
    return RetrievalEvidence(
        resource_id="res-2024-ds-003",
        resource_version="v3",
        chunk_id="chunk-8f21c9a4",
        content="栈只允许在一端插入和删除，遵循后进先出原则。",
        source_locator=SourceLocator(page_start=87),
        evidence_id="ev-001",
        rank=1,
        retrieval_trace_id="trace-001",
    )


def _knowledge_point() -> KnowledgePointTag:
    return KnowledgePointTag(
        kp_id="kp-ds-stack-001",
        name="栈（Stack）",
        course_id="course-ds-2024",
        chapter_path=["第3章 线性表"],
        confidence=0.96,
        status=KnowledgePointStatus.CONFIRMED,
    )


def _request(question_type: QuestionType) -> GenerationRequest:
    return GenerationRequest(
        course_id="course-ds-2024",
        question_type=question_type,
        requirement=f"生成一道 {question_type} 题",
        knowledge_points=[_knowledge_point()],
        source_evidence=[_evidence()],
    )


def _service() -> QuestionAIService:
    return QuestionAIService(MockQuestionGenerator(now=lambda: _NOW), now=lambda: _NOW)


def test_single_choice_draft_passes_validation() -> None:
    draft = _service().generate(_request(QuestionType.SINGLE_CHOICE))

    assert draft.status is DraftStatus.PENDING_REVIEW
    assert draft.standard_answer == {"choice": "B"}
    assert len(draft.options) == 3


def test_multiple_choice_draft_passes_validation() -> None:
    draft = _service().generate(_request(QuestionType.MULTIPLE_CHOICE))

    assert draft.status is DraftStatus.PENDING_REVIEW
    assert draft.standard_answer == {"choices": ["A", "B", "D"]}


def test_true_false_draft_passes_validation() -> None:
    draft = _service().generate(_request(QuestionType.TRUE_FALSE))

    assert draft.status is DraftStatus.PENDING_REVIEW
    assert draft.standard_answer == {"value": True}
    # 判断题不需要选项，校验不应因缺选项报错。
    assert draft.options == []


def test_fill_blank_draft_passes_validation() -> None:
    draft = _service().generate(_request(QuestionType.FILL_BLANK))

    assert draft.status is DraftStatus.PENDING_REVIEW
    assert draft.standard_answer == {"blanks": ["栈顶"]}


def test_draft_id_differs_by_question_type() -> None:
    service = _service()
    ids = {
        service.generate(_request(question_type)).draft_id
        for question_type in (
            QuestionType.SINGLE_CHOICE,
            QuestionType.MULTIPLE_CHOICE,
            QuestionType.TRUE_FALSE,
            QuestionType.FILL_BLANK,
        )
    }

    assert len(ids) == 4


def test_missing_upstream_evidence_is_rejected() -> None:
    # 上游没有给证据时，草稿必须被打回，而不是伪造来源。
    request = GenerationRequest(
        course_id="course-ds-2024",
        question_type=QuestionType.TRUE_FALSE,
        requirement="生成一道判断题",
        knowledge_points=[_knowledge_point()],
    )
    draft = _service().generate(request)

    assert draft.status is DraftStatus.REJECTED
    codes = {check.check_id for check in draft.quality_report.checks}
    assert "EVIDENCE_MISSING" in codes


def test_unsupported_question_type_raises() -> None:
    generator = MockQuestionGenerator(now=lambda: _NOW)

    with pytest.raises(ValueError, match="SHORT_ANSWER"):
        generator(_request(QuestionType.SHORT_ANSWER))
