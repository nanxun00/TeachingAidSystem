"""C 模块出题草稿的确定性校验与查重测试。

全部使用合成数据；不访问模型、数据库或网络。
"""

from datetime import UTC, datetime

from app.contracts.resources import RetrievalEvidence, SourceLocator
from app.modules.question_ai.schemas import (
    DraftStatus,
    DifficultyLevel,
    GenerationRequest,
    GeneratorMeta,
    KnowledgePointStatus,
    KnowledgePointTag,
    QuestionDraft,
    QuestionOption,
    QuestionType,
)
from app.modules.question_ai.service import QuestionAIService

_NOW = datetime(2026, 12, 4, 10, 0, tzinfo=UTC)
_STEM = "下列关于栈（Stack）特性的叙述中，正确的是（　）。"


def _evidence(chunk_id: str = "chunk-8f21c9a4") -> RetrievalEvidence:
    return RetrievalEvidence(
        resource_id="res-2024-ds-003",
        resource_version="v3",
        chunk_id=chunk_id,
        content="栈只允许在一端插入和删除，遵循后进先出原则。",
        source_locator=SourceLocator(page_start=87),
        evidence_id=f"ev-{chunk_id}",
        rank=1,
        retrieval_trace_id="trace-001",
    )


def _knowledge_point(status: KnowledgePointStatus = KnowledgePointStatus.CONFIRMED) -> KnowledgePointTag:
    return KnowledgePointTag(
        kp_id="kp-ds-stack-001",
        name="栈（Stack）",
        course_id="course-ds-2024",
        chapter_path=["第3章 线性表"],
        confidence=0.96,
        status=status,
    )


def _draft(**overrides: object) -> QuestionDraft:
    fields: dict[str, object] = {
        "draft_id": "draft-20261204-0001",
        "question_type": QuestionType.SINGLE_CHOICE,
        "stem": _STEM,
        "standard_answer": {"choice": "B"},
        "explanation": "栈遵循后进先出，插入和删除均在栈顶进行。",
        "score": 2.0,
        "difficulty": DifficultyLevel.EASY,
        "difficulty_coefficient": 0.35,
        "options": [
            QuestionOption(key="A", content="栈允许在两端同时插入和删除"),
            QuestionOption(key="B", content="栈遵循后进先出，插入和删除均在栈顶"),
            QuestionOption(key="C", content="栈遵循先进先出"),
        ],
        "knowledge_points": [_knowledge_point()],
        "source_evidence": [_evidence()],
        "generator_meta": GeneratorMeta(generator="SYNTHETIC", created_at=_NOW),
    }
    fields.update(overrides)
    return QuestionDraft.model_validate(fields)


def _request() -> GenerationRequest:
    return GenerationRequest(
        course_id="course-ds-2024",
        question_type=QuestionType.SINGLE_CHOICE,
        requirement="生成一道考查栈特性的单选题",
        knowledge_points=[_knowledge_point()],
        source_evidence=[_evidence()],
    )


def _service(generator=None, similarity=None) -> QuestionAIService:
    return QuestionAIService(
        generator or (lambda request: _draft()),
        semantic_similarity=similarity,
        now=lambda: _NOW,
    )


def test_valid_draft_can_be_submitted() -> None:
    draft = _service().generate(_request())

    assert draft.status is DraftStatus.PENDING_REVIEW
    assert draft.quality_report is not None
    assert draft.quality_report.overall_passed is True
    assert draft.warnings == []


def test_answer_outside_options_is_rejected() -> None:
    draft = _service(lambda request: _draft(standard_answer={"choice": "Z"})).generate(_request())

    assert draft.status is DraftStatus.REJECTED
    codes = {check.check_id for check in draft.quality_report.checks}
    assert "ANSWER_NOT_IN_OPTIONS" in codes


def test_single_choice_requires_two_options() -> None:
    draft = _service(
        lambda request: _draft(options=[QuestionOption(key="A", content="只有一个选项")])
    ).generate(_request())

    codes = {check.check_id for check in draft.quality_report.checks}
    assert "OPTION_COUNT" in codes
    assert draft.status is DraftStatus.REJECTED


def test_missing_evidence_is_rejected() -> None:
    draft = _service(lambda request: _draft(source_evidence=[])).generate(_request())

    codes = {check.check_id for check in draft.quality_report.checks}
    assert "EVIDENCE_MISSING" in codes


def test_unconfirmed_knowledge_point_only_warns() -> None:
    draft = _service(
        lambda request: _draft(
            knowledge_points=[_knowledge_point(KnowledgePointStatus.PENDING_CONFIRM)]
        )
    ).generate(_request())

    # 候选标签不阻止送审，但必须留下提示。
    assert draft.status is DraftStatus.PENDING_REVIEW
    assert any("未确认" in warning for warning in draft.warnings)


def test_exact_duplicate_ignores_punctuation_and_spaces() -> None:
    existing = [
        _draft(draft_id="draft-20261128-0142", stem="下列关于栈 (Stack) 特性的叙述中，正确的是?"),
    ]
    result = _service().check_duplicates(_draft(), existing)

    assert result.exact_duplicate is True
    assert result.exact_matched_question_ids == ["draft-20261128-0142"]


def test_semantic_duplicate_above_threshold_is_reported() -> None:
    existing = [_draft(draft_id="draft-20261128-0142", stem="关于栈的基本特性，下列说法正确的是")]
    result = _service(similarity=lambda left, right: 0.88).check_duplicates(_draft(), existing)

    assert result.exact_duplicate is False
    assert len(result.semantic_candidates) == 1
    candidate = result.semantic_candidates[0]
    assert candidate.draft_id == "draft-20261128-0142"
    assert candidate.similarity == 0.88
    assert candidate.reason


def test_semantic_similarity_below_threshold_is_ignored() -> None:
    existing = [_draft(draft_id="draft-20261128-0142", stem="完全不同的另一道题内容")]
    result = _service(similarity=lambda left, right: 0.30).check_duplicates(_draft(), existing)

    assert result.semantic_candidates == []


def test_generate_runs_duplicate_check_when_corpus_given() -> None:
    existing = [_draft(draft_id="draft-20261128-0142", stem="关于栈的基本特性，下列说法正确的是")]
    draft = _service(similarity=lambda left, right: 0.88).generate(
        _request(), existing_drafts=existing
    )

    assert draft.duplicate_check is not None
    assert any("疑似重复" in warning for warning in draft.warnings)


def test_generator_receives_the_request_unchanged() -> None:
    seen: list[GenerationRequest] = []

    def generator(request: GenerationRequest) -> QuestionDraft:
        seen.append(request)
        return _draft()

    request = _request()
    _service(generator).generate(request)

    assert seen == [request]
