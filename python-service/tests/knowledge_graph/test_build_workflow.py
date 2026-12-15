"""构建工作流：幂等、状态策略、方向折叠与版本推进。"""

from __future__ import annotations

import pytest

from app.modules.knowledge_graph.entities import ids
from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.errors import GraphValidationError
from app.modules.knowledge_graph.schemas import (
    KnowledgePointStatus,
    RelationStatus,
    RelationType,
)
from app.modules.knowledge_graph.service import KnowledgeGraphService
from app.modules.knowledge_graph.settings import KnowledgeGraphSettings
from app.modules.knowledge_graph.storage.memory import InMemoryGraphStore
from tests.knowledge_graph.conftest import FixedClock, make_chunk


def find_by_name(service: KnowledgeGraphService, name: str):
    matches = service.store.find_points("course-ds-demo", norm.name_key(name))
    assert matches, f"missing knowledge point: {name}"
    return matches[0]


def test_build_creates_candidates_as_pending(
    service: KnowledgeGraphService, mock_chunks
) -> None:
    result = service.build_graph(mock_chunks)
    assert result.graph_version == "v1"
    assert result.point_count > 0
    assert result.relation_count > 0
    assert result.pending_point_count == result.point_count
    assert result.pending_relation_count == result.relation_count
    assert all(
        point.status is KnowledgePointStatus.PENDING_CONFIRMATION
        for point in service.store.list_points("course-ds-demo")
    )


def test_auto_confirm_policy_confirms_sourced_candidates(
    store: InMemoryGraphStore,
    auto_confirm_settings: KnowledgeGraphSettings,
    fixed_clock: FixedClock,
    mock_chunks,
) -> None:
    service = KnowledgeGraphService(
        store=store, settings=auto_confirm_settings, clock=fixed_clock
    )
    result = service.build_graph(mock_chunks)
    assert result.pending_point_count == 0
    assert all(
        point.status is KnowledgePointStatus.CONFIRMED
        for point in store.list_points("course-ds-demo")
    )


def test_rebuild_reuses_ids_without_duplicates(
    store: InMemoryGraphStore, settings: KnowledgeGraphSettings, fixed_clock: FixedClock,
    mock_chunks,
) -> None:
    service = KnowledgeGraphService(store=store, settings=settings, clock=fixed_clock)
    first = service.build_graph(mock_chunks)
    points_after_first = {(p.knowledge_point_id, p.name) for p in store.list_points("course-ds-demo")}
    relations_after_first = store.relation_count("course-ds-demo")

    second = service.build_graph(mock_chunks)
    points_after_second = {(p.knowledge_point_id, p.name) for p in store.list_points("course-ds-demo")}

    assert first.graph_version == "v1"
    assert second.graph_version == "v2"
    assert points_after_first == points_after_second
    assert store.relation_count("course-ds-demo") == relations_after_first
    assert len(points_after_second) == first.point_count


def test_idempotency_key_replays_first_result(
    service: KnowledgeGraphService, mock_chunks
) -> None:
    first = service.build_graph(mock_chunks, idempotency_key="build-1")
    replay = service.build_graph(mock_chunks, idempotency_key="build-1")
    assert replay.idempotent_replay is True
    assert replay.graph_version == first.graph_version
    assert service.build_graph(mock_chunks).graph_version == "v2"


def test_part_of_is_folded_to_reversed_contains(service: KnowledgeGraphService) -> None:
    chunk = make_chunk("循环队列属于队列。", section_path=(), chunk_id="chunk-fold")
    service.build_graph([chunk])
    queue = find_by_name(service, "队列")
    circular = find_by_name(service, "循环队列")
    relations = service.store.list_relations("course-ds-demo")
    assert len(relations) == 1
    relation = relations[0]
    assert relation.relation_type is RelationType.CONTAINS
    assert relation.source_knowledge_point_id == queue.knowledge_point_id
    assert relation.target_knowledge_point_id == circular.knowledge_point_id


def test_successor_is_folded_to_reversed_prerequisite(service: KnowledgeGraphService) -> None:
    chunk = make_chunk("二叉搜索树是二叉树的后继。", section_path=(), chunk_id="chunk-succ")
    service.build_graph([chunk])
    binary_tree = find_by_name(service, "二叉树")
    bst = find_by_name(service, "二叉搜索树")
    relation = service.store.list_relations("course-ds-demo")[0]
    assert relation.relation_type is RelationType.PREREQUISITE
    assert relation.source_knowledge_point_id == binary_tree.knowledge_point_id
    assert relation.target_knowledge_point_id == bst.knowledge_point_id


def test_confirmed_status_survives_rebuild(
    service: KnowledgeGraphService, mock_chunks, actor
) -> None:
    service.build_graph(mock_chunks)
    recursive = find_by_name(service, "递归")
    service.confirm_knowledge_point("course-ds-demo", recursive.knowledge_point_id, actor=actor)

    service.build_graph(mock_chunks)
    refreshed = find_by_name(service, "递归")
    assert refreshed.knowledge_point_id == recursive.knowledge_point_id
    assert refreshed.status is KnowledgePointStatus.CONFIRMED


def test_rejected_relation_survives_rebuild(
    service: KnowledgeGraphService, mock_chunks, actor
) -> None:
    service.build_graph(mock_chunks)
    relation = service.store.list_relations("course-ds-demo")[0]
    service.set_relation_status(
        "course-ds-demo", relation.relation_id, RelationStatus.REJECTED, actor=actor
    )
    service.build_graph(mock_chunks)
    refreshed = service.store.get_relation(relation.relation_id)
    assert refreshed is not None
    assert refreshed.status is RelationStatus.REJECTED


def test_alignment_merges_alias_candidates(service: KnowledgeGraphService) -> None:
    chunks = [
        make_chunk("二叉搜索树（BST）是一种有序的二叉树。", chunk_id="chunk-a"),
        make_chunk("BST是一种支持快速查找的树。", chunk_id="chunk-b", chunk_index=1),
    ]
    result = service.build_graph(chunks)
    assert result.merged_point_count >= 1
    assert any(
        merge.canonical_name == "二叉搜索树" for merge in result.alignment_merges
    )
    matches = service.store.find_points("course-ds-demo", norm.name_key("bst"))
    assert len(matches) == 1
    assert matches[0].name == "二叉搜索树"


def test_empty_chunk_returns_zero_counts(service: KnowledgeGraphService) -> None:
    result = service.build_graph([make_chunk("   ")])
    assert result.point_count == 0
    assert result.relation_count == 0
    assert result.graph_version == service.store.current_version("course-ds-demo")
    assert "no knowledge point candidate extracted" in result.warnings


def test_mixed_courses_rejected(service: KnowledgeGraphService) -> None:
    with pytest.raises(GraphValidationError):
        service.build_graph(
            [
                make_chunk("栈是一种线性表。", chunk_id="a"),
                make_chunk("队列是一种线性表。", chunk_id="b", course_id="course-other"),
            ]
        )


def test_chunk_limit_enforced(
    store: InMemoryGraphStore, fixed_clock: FixedClock
) -> None:
    service = KnowledgeGraphService(
        store=store,
        settings=KnowledgeGraphSettings(max_chunks_per_build=1),
        clock=fixed_clock,
    )
    with pytest.raises(GraphValidationError):
        service.build_graph(
            [
                make_chunk("栈是一种线性表。", chunk_id="a"),
                make_chunk("队列是一种线性表。", chunk_id="b", chunk_index=1),
            ]
        )


def test_empty_chunk_list_rejected(service: KnowledgeGraphService) -> None:
    with pytest.raises(GraphValidationError):
        service.build_graph([])


def test_build_emits_structured_summary_log(
    service: KnowledgeGraphService, mock_chunks, caplog
) -> None:
    """构建写一条摘要日志，只含标识与计数，不含正文字段。"""
    import logging

    with caplog.at_level(logging.INFO, logger="teaching_aid.knowledge_graph"):
        service.build_graph(mock_chunks)
    records = [r for r in caplog.records if r.name == "teaching_aid.knowledge_graph"]
    assert records
    message = records[-1].getMessage()
    assert "course=course-ds-demo" in message
    assert "version=v1" in message
    assert "递归" not in message
    assert "函数调用自身" not in message


def test_deterministic_ids(service: KnowledgeGraphService, mock_chunks) -> None:
    service.build_graph(mock_chunks)
    recursive = find_by_name(service, "递归")
    assert recursive.knowledge_point_id == ids.knowledge_point_id(
        "course-ds-demo", norm.name_key("递归")
    )
