"""knowledge_graph 测试共用的合成语料与装配器。

Mock DocumentChunk 由 JSON 语料按 A 的公开契约装配，不读取任何真实课程资料，
也不访问 A 的存储；时间源固定，保证版本与修订断言可重复。
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic.alias_generators import to_camel
from pydantic import BaseModel

from app.contracts.resources import DocumentChunk, SourceLocator
from app.modules.knowledge_graph.schemas import (
    CorrectionActor,
    KnowledgePoint,
    KnowledgePointStatus,
    KnowledgeRelation,
    RelationStatus,
    RelationType,
    SourceReference,
)
from app.modules.knowledge_graph.service import KnowledgeGraphService
from app.modules.knowledge_graph.settings import KnowledgeGraphSettings
from app.modules.knowledge_graph.storage.memory import InMemoryGraphStore

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "fixtures" / "knowledge_graph"
FIXED_NOW = datetime(2026, 3, 1, 8, 0, tzinfo=UTC)


def load_corpus() -> dict:
    return json.loads((FIXTURE_ROOT / "mock_chunks.json").read_text(encoding="utf-8"))


def load_gold() -> dict:
    return json.loads((FIXTURE_ROOT / "gold_labels.json").read_text(encoding="utf-8"))


class FixedClock:
    """固定时钟；`tick()` 前进一分钟，用于验证修订顺序。"""

    def __init__(self, current: datetime = FIXED_NOW) -> None:
        self._current = current

    def __call__(self) -> datetime:
        return self._current

    def tick(self) -> datetime:
        self._current = self._current.replace(minute=self._current.minute + 1)
        return self._current


def assemble_chunks(corpus: dict) -> list[DocumentChunk]:
    """按契约装配 DocumentChunk：保留资源版本字符串与来源定位。"""
    chunks: list[DocumentChunk] = []
    for index, item in enumerate(corpus["chunks"]):
        chunks.append(
            DocumentChunk(
                resource_id=corpus["resourceId"],
                resource_version=corpus["resourceVersion"],
                chunk_id=item["chunkId"],
                content=item["content"],
                source_locator=SourceLocator(
                    page_start=item["chunkIndex"] + 1,
                    paragraph_index=0,
                ),
                document_id=corpus["documentId"],
                course_id=corpus["courseId"],
                chapter_id=item["chapterId"],
                chunk_index=item["chunkIndex"],
                content_hash=f"hash-{item['chunkId']}",
                section_path=item["sectionPath"],
                chunker_name=corpus["chunkerName"],
                chunker_version=corpus["chunkerVersion"],
                created_at=FIXED_NOW,
            )
        )
    assert len(chunks) == len(corpus["chunks"])
    return chunks


def make_chunk(
    content: str,
    *,
    chunk_id: str = "chunk-test-1",
    chunk_index: int = 0,
    course_id: str = "course-ds-demo",
    chapter_id: str = "ch-recursion",
    section_path: Sequence[str] = ("第1章 递归",),
    document_id: str = "doc-ds-01",
) -> DocumentChunk:
    """构造单块测试数据，字段与 A 的 DocumentChunk 契约一致。"""
    return DocumentChunk(
        resource_id="res-ds-01",
        resource_version="03",
        chunk_id=chunk_id,
        content=content,
        source_locator=SourceLocator(page_start=chunk_index + 1),
        document_id=document_id,
        course_id=course_id,
        chapter_id=chapter_id,
        chunk_index=chunk_index,
        content_hash=f"hash-{chunk_id}",
        section_path=tuple(section_path),
        chunker_name="mock-chunker",
        chunker_version="1.0.0",
        created_at=FIXED_NOW,
    )


@pytest.fixture()
def fixed_clock() -> FixedClock:
    return FixedClock()

@pytest.fixture()
def corpus() -> dict:
    return load_corpus()


@pytest.fixture()
def gold() -> dict:
    return load_gold()


@pytest.fixture()
def mock_chunks(corpus: dict) -> list[DocumentChunk]:
    return assemble_chunks(corpus)


@pytest.fixture()
def store() -> InMemoryGraphStore:
    return InMemoryGraphStore()


@pytest.fixture()
def settings() -> KnowledgeGraphSettings:
    """默认策略：抽取结果一律待确认。"""
    return KnowledgeGraphSettings(neo4j_uri=None)


@pytest.fixture()
def auto_confirm_settings() -> KnowledgeGraphSettings:
    """显式开启自动确认，用于验证阈值分支；阈值调低以便合成语料覆盖。"""
    return KnowledgeGraphSettings(
        allow_auto_confirm=True,
        auto_confirm_confidence=0.5,
        min_point_confidence=0.5,
        min_relation_confidence=0.5,
    )


@pytest.fixture()
def service(
    store: InMemoryGraphStore,
    settings: KnowledgeGraphSettings,
    fixed_clock: FixedClock,
) -> KnowledgeGraphService:
    return KnowledgeGraphService(store=store, settings=settings, clock=fixed_clock)


@pytest.fixture()
def actor() -> CorrectionActor:
    return CorrectionActor(user_id="teacher-001", request_id="req-kg-1")


def make_source(chunk_id: str = "chunk-test-1") -> SourceReference:
    """按契约构造来源引用；用于不经过抽取直接构造节点的用例。"""
    return SourceReference.from_chunk(make_chunk("", chunk_id=chunk_id))


def _apply_overrides(model: type[BaseModel], base: dict, overrides: dict) -> dict:
    """允许调用方用 snake_case 或 camelCase 覆盖字段，避免重复关键字。"""
    by_alias = {to_camel(name): name for name in model.model_fields}
    for key, value in overrides.items():
        base[by_alias.get(key, key)] = value
    return base


def make_point(**overrides) -> KnowledgePoint:
    base: dict = {
        "knowledge_point_id": "kp_test",
        "course_id": "course-ds-demo",
        "name": "递归",
        "status": KnowledgePointStatus.PENDING_CONFIRMATION,
        "confidence": 0.8,
        "graph_version": "v1",
        "source_references": (make_source(),),
        "created_at": FIXED_NOW,
        "updated_at": FIXED_NOW,
    }
    return KnowledgePoint(**_apply_overrides(KnowledgePoint, base, overrides))


def make_relation(**overrides) -> KnowledgeRelation:
    base: dict = {
        "relation_id": "rel_test",
        "course_id": "course-ds-demo",
        "source_knowledge_point_id": "kp_a",
        "target_knowledge_point_id": "kp_b",
        "relation_type": RelationType.PREREQUISITE,
        "status": RelationStatus.PENDING_CONFIRMATION,
        "confidence": 0.8,
        "graph_version": "v1",
        "source_references": (make_source(),),
        "created_at": FIXED_NOW,
        "updated_at": FIXED_NOW,
    }
    return KnowledgeRelation(**_apply_overrides(KnowledgeRelation, base, overrides))
