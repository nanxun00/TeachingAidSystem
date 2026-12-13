"""C 模块的跨模块契约测试。

覆盖三个方向：
  A → C：`RetrievalEvidence` 能被 C 直接消费，并原样出现在草稿来源里；
  B → C：`KnowledgePoint` 的字段与状态需要映射，映射规则在此固定下来；
  C → Java/前端：`QuestionDraft` 与评分建议以 camelCase 序列化，字段齐全。

字段名以 `docs/contracts/python-data.md` 第 4 节为准。B 的字段名与状态枚举与 C
不同，差异见 `docs/features/question-grading-ai/CONTRACTS.md` §2.2。
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.contracts.resources import RetrievalEvidence
from app.modules.grading_ai.schemas import (
    GradingRequest,
    HitLevel,
    RubricItem,
    SubjectiveGradingSuggestion,
)
from app.modules.grading_ai.service import GradingAIService
from app.modules.question_ai.schemas import (
    DraftStatus,
    GenerationRequest,
    KnowledgePointStatus,
    KnowledgePointTag,
    QuestionDraft,
    QuestionType,
)
from app.modules.question_ai.service import QuestionAIService

FIXTURE = Path(__file__).resolve().parents[2] / "docs" / "fixtures" / "question-grading.json"
NOW = datetime(2026, 12, 13, 10, 0, tzinfo=UTC)

# B 的 KnowledgePointStatus → C 的 KnowledgePointStatus。
# 该映射是 C 侧的适配约定，改动需同步 CONTRACTS.md §2.2 与 §8。
_GRAPH_STATUS_TO_TAG_STATUS = {
    "CONFIRMED": KnowledgePointStatus.CONFIRMED,
    "PENDING_CONFIRMATION": KnowledgePointStatus.PENDING_CONFIRM,
    "MERGED": KnowledgePointStatus.DEPRECATED,
    "DISABLED": KnowledgePointStatus.DEPRECATED,
}


def _knowledge_point_from_graph() -> dict:
    """模拟 B 模块输出的知识点（B 的字段名，camelCase）。"""
    return {
        "knowledgePointId": "kp-ds-stack-001",
        "courseId": "course-ds-2024",
        "name": "栈（Stack）",
        "aliases": ["Stack", "堆栈"],
        "description": "只允许在一端插入和删除的线性表",
        "chapterId": "ch-ds-3",
        "sectionPath": ["第3章 线性表", "3.2 栈与队列"],
        "weight": 0.15,
        "confidence": 0.96,
        "status": "CONFIRMED",
        "graphVersion": "kg-v1",
    }


def tag_from_graph(point: dict) -> KnowledgePointTag:
    """B → C 的适配：字段改名 + 状态枚举映射。"""
    return KnowledgePointTag(
        kp_id=point["knowledgePointId"],
        name=point["name"],
        course_id=point["courseId"],
        chapter_path=list(point.get("sectionPath", [])),
        weight=point.get("weight"),
        confidence=point.get("confidence") or 0.0,
        status=_GRAPH_STATUS_TO_TAG_STATUS[point["status"]],
    )


def _evidence() -> RetrievalEvidence:
    return RetrievalEvidence(
        resource_id="res-2024-ds-003",
        resource_version="v3",
        chunk_id="chunk-8f21c9a4",
        content="栈只允许在一端插入和删除，遵循后进先出原则。",
        source_locator={"pageStart": 87},
        evidence_id="ev-0001",
        rank=1,
        retrieval_trace_id="trace-20261213-0001",
    )


def _service() -> QuestionAIService:
    return QuestionAIService(lambda request: _draft(), now=lambda: NOW)


def _draft() -> QuestionDraft:
    from app.modules.question_ai.schemas import (
        DifficultyLevel,
        GeneratorMeta,
        QuestionOption,
    )

    return QuestionDraft(
        draft_id="draft-20261213-sc",
        question_type=QuestionType.SINGLE_CHOICE,
        stem="下列关于栈特性的叙述，正确的是",
        standard_answer={"choice": "B"},
        explanation="栈遵循后进先出，插入和删除均在栈顶。",
        score=2.0,
        difficulty=DifficultyLevel.EASY,
        difficulty_coefficient=0.35,
        options=[
            QuestionOption(key="A", content="栈允许两端插入删除"),
            QuestionOption(key="B", content="栈遵循后进先出"),
        ],
        knowledge_points=[tag_from_graph(_knowledge_point_from_graph())],
        source_evidence=[_evidence()],
        generator_meta=GeneratorMeta(generator="CONTRACT-TEST", created_at=NOW),
    )


# ───────────────────────── A → C ─────────────────────────


def test_a_retrieval_evidence_is_consumed_unchanged() -> None:
    draft = _service().generate(
        GenerationRequest(
            course_id="course-ds-2024",
            question_type=QuestionType.SINGLE_CHOICE,
            requirement="出题",
            knowledge_points=[tag_from_graph(_knowledge_point_from_graph())],
            source_evidence=[_evidence()],
        )
    )

    assert len(draft.source_evidence) == 1
    evidence = draft.source_evidence[0]
    # 直接复用 A 的契约对象，没有复制成平行结构
    assert isinstance(evidence, RetrievalEvidence)
    assert evidence.chunk_id == "chunk-8f21c9a4"
    assert evidence.resource_version == "v3"
    assert evidence.source_locator.page_start == 87


# ───────────────────────── B → C ─────────────────────────


def test_b_knowledge_point_maps_to_c_tag() -> None:
    tag = tag_from_graph(_knowledge_point_from_graph())

    assert tag.kp_id == "kp-ds-stack-001"
    assert tag.name == "栈（Stack）"
    assert tag.chapter_path == ["第3章 线性表", "3.2 栈与队列"]
    assert tag.status is KnowledgePointStatus.CONFIRMED
    # 序列化回 camelCase，供 Java/前端读取
    payload = tag.model_dump(mode="json", by_alias=True)
    assert payload["kpId"] == "kp-ds-stack-001"
    assert payload["chapterPath"] == ["第3章 线性表", "3.2 栈与队列"]


@pytest.mark.parametrize(
    ("graph_status", "tag_status"),
    [
        ("CONFIRMED", KnowledgePointStatus.CONFIRMED),
        ("PENDING_CONFIRMATION", KnowledgePointStatus.PENDING_CONFIRM),
        ("MERGED", KnowledgePointStatus.DEPRECATED),
        ("DISABLED", KnowledgePointStatus.DEPRECATED),
    ],
)
def test_b_status_enum_mapping(graph_status: str, tag_status: KnowledgePointStatus) -> None:
    point = _knowledge_point_from_graph() | {"status": graph_status}

    assert tag_from_graph(point).status is tag_status


def test_confirmed_tag_keeps_draft_pending_review() -> None:
    # 已确认知识点 + 有证据 → 草稿可以送审
    draft = _service().generate(
        GenerationRequest(
            course_id="course-ds-2024",
            question_type=QuestionType.SINGLE_CHOICE,
            requirement="出题",
            knowledge_points=[tag_from_graph(_knowledge_point_from_graph())],
            source_evidence=[_evidence()],
        )
    )

    assert draft.status is DraftStatus.PENDING_REVIEW


# ───────────────────────── C → Java/前端 ─────────────────────────


def test_question_draft_serializes_to_camel_case() -> None:
    payload = _draft().model_dump(mode="json", by_alias=True)

    for key in (
        "draftId", "questionType", "stem", "standardAnswer", "explanation",
        "score", "difficulty", "difficultyCoefficient", "options",
        "knowledgePoints", "sourceEvidence", "status", "warnings", "generatorMeta",
    ):
        assert key in payload, f"缺少字段 {key}"
    # 不应出现 snake_case 键
    assert "draft_id" not in payload


def test_grading_suggestion_serializes_to_camel_case() -> None:
    request = GradingRequest(
        submission_id="sub-001",
        question_id="q-001",
        course_id="course-ds-2024",
        student_answer="栈是后进先出的，插入删除都在栈顶。",
        rubric=[
            RubricItem(
                item_id="r1", description="说明后进先出", max_score=10.0,
                keywords=["后进先出"], match_mode="ANY",
            )
        ],
        max_score=10.0,
    )
    suggestion = GradingAIService(now=lambda: NOW).suggest(request)
    payload = suggestion.model_dump(mode="json", by_alias=True)

    for key in (
        "suggestionId", "submissionId", "questionId", "suggestedScore", "maxScore",
        "confidence", "needsHumanReview", "reviewReasons", "criterionResults",
        "feedback", "createdAt",
    ):
        assert key in payload, f"缺少字段 {key}"
    assert suggestion.criterion_results[0].hit is HitLevel.FULL


# ───────────────────────── 样例文件 ─────────────────────────


def test_fixture_is_loadable_and_matches_models() -> None:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))

    assert set(data) >= {
        "aToC_retrievalEvidence",
        "cGenerationRequest",
        "cQuestionDraft",
        "javaToC_gradingRequest",
        "cSubjectiveGradingSuggestion",
    }

    # 样例必须能被模型重新解析，否则说明样例与代码不一致
    evidence = RetrievalEvidence.model_validate(data["aToC_retrievalEvidence"])
    assert evidence.evidence_id == "ev-0001"

    draft = QuestionDraft.model_validate(data["cQuestionDraft"])
    assert draft.status is DraftStatus.PENDING_REVIEW
    assert draft.source_evidence[0].chunk_id == evidence.chunk_id

    suggestion = SubjectiveGradingSuggestion.model_validate(
        data["cSubjectiveGradingSuggestion"]
    )
    assert 0.0 <= suggestion.confidence <= 1.0
    assert suggestion.suggested_score <= suggestion.max_score
