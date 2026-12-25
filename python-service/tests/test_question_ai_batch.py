"""C 模块批量出题的测试。

全部使用合成数据和确定性生成器，不访问模型、数据库或网络。
"""

from datetime import UTC, datetime

import pytest

from app.contracts.resources import RetrievalEvidence, SourceLocator
from app.modules.question_ai.schemas import (
    DifficultyLevel,
    DraftStatus,
    GenerationRequest,
    GeneratorMeta,
    KnowledgePointStatus,
    KnowledgePointTag,
    QuestionDraft,
    QuestionOption,
    QuestionType,
)
from app.modules.question_ai.service import QuestionAIService

_NOW = datetime(2026, 12, 24, 10, 0, tzinfo=UTC)


def _evidence() -> RetrievalEvidence:
    return RetrievalEvidence(
        resource_id="res-2024-ds-003",
        resource_version="v3",
        chunk_id="chunk-8f21c9a4",
        content="栈只允许在一端插入和删除，遵循后进先出原则。",
        source_locator=SourceLocator(page_start=87),
        evidence_id="ev-1",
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


def _draft(stem: str = "下列关于栈的叙述，正确的是（　）。", draft_id: str = "draft-20261224-sc") -> QuestionDraft:
    return QuestionDraft(
        draft_id=draft_id,
        question_type=QuestionType.SINGLE_CHOICE,
        stem=stem,
        standard_answer={"choice": "B"},
        explanation="栈遵循后进先出，操作在栈顶。",
        score=2.0,
        difficulty=DifficultyLevel.EASY,
        difficulty_coefficient=0.35,
        options=[
            QuestionOption(key="A", content="栈允许在两端插入删除"),
            QuestionOption(key="B", content="栈遵循后进先出，操作在栈顶"),
        ],
        knowledge_points=[_knowledge_point()],
        source_evidence=[_evidence()],
        generator_meta=GeneratorMeta(generator="SYNTHETIC", created_at=_NOW),
    )


def _request(count: int = 1) -> GenerationRequest:
    return GenerationRequest(
        course_id="course-ds-2024",
        question_type=QuestionType.SINGLE_CHOICE,
        requirement="生成考查栈特性的单选题",
        knowledge_points=[_knowledge_point()],
        source_evidence=[_evidence()],
        count=count,
    )


def _service(generator, similarity=None) -> QuestionAIService:
    return QuestionAIService(generator, semantic_similarity=similarity, now=lambda: _NOW)


def test_generate_many_returns_requested_number_with_unique_ids() -> None:
    index = {"n": 0}

    def generator(request: GenerationRequest) -> QuestionDraft:
        index["n"] += 1
        return _draft(stem=f"栈的第 {index['n']} 个问题（　）。")

    drafts = _service(generator).generate_many(_request(count=3))

    assert len(drafts) == 3
    ids = [draft.draft_id for draft in drafts]
    assert len(set(ids)) == 3
    assert ids == [
        "draft-20261224-sc-1",
        "draft-20261224-sc-2",
        "draft-20261224-sc-3",
    ]
    assert all(draft.quality_report is not None for draft in drafts)
    assert all(draft.status is DraftStatus.PENDING_REVIEW for draft in drafts)


def test_generate_many_flags_duplicates_inside_the_batch() -> None:
    def generator(request: GenerationRequest) -> QuestionDraft:
        return _draft(stem="完全相同的题干。")

    drafts = _service(generator).generate_many(_request(count=3))

    assert drafts[0].duplicate_check is None
    assert drafts[1].duplicate_check is not None
    assert drafts[1].duplicate_check.exact_duplicate is True
    assert drafts[2].duplicate_check.exact_duplicate is True
    assert any("疑似重复" in warning for warning in drafts[1].warnings)
    assert any("疑似重复" in warning for warning in drafts[2].warnings)


def test_generate_many_passes_single_requests_to_generator() -> None:
    seen: list[int] = []

    def generator(request: GenerationRequest) -> QuestionDraft:
        seen.append(request.count)
        return _draft(stem=f"第 {len(seen)} 题。")

    _service(generator).generate_many(_request(count=3))

    assert seen == [1, 1, 1]


def test_generate_rejects_count_greater_than_one() -> None:
    with pytest.raises(ValueError):
        _service(lambda request: _draft()).generate(_request(count=2))


def test_generate_many_flags_duplicates_against_existing_drafts() -> None:
    existing = _draft(stem="下列关于栈的叙述，正确的是（　）。", draft_id="draft-old-001")

    drafts = _service(lambda request: _draft()).generate_many(
        _request(count=1), existing_drafts=[existing]
    )

    assert drafts[0].duplicate_check is not None
    assert drafts[0].duplicate_check.exact_duplicate is True
    assert "draft-old-001" in drafts[0].duplicate_check.exact_matched_question_ids
