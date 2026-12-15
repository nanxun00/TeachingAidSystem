"""端到端集成：Mock 文档块 → 抽取 → 对齐 → 持久化 → 查询 → 导出 → 校准。"""

from __future__ import annotations

import json

import pytest

from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.schemas import (
    KnowledgePointStatus,
    RelationStatus,
)
from app.modules.knowledge_graph.service import KnowledgeGraphService

COURSE = "course-ds-demo"


@pytest.fixture()
def built(service: KnowledgeGraphService, mock_chunks) -> KnowledgeGraphService:
    service.build_graph(mock_chunks)
    return service


def confirm_everything(service: KnowledgeGraphService, actor) -> None:
    pending = service.list_pending(COURSE)
    for point in pending.points:
        service.confirm_knowledge_point(COURSE, point.knowledge_point_id, actor=actor)
    for relation in service.list_pending(COURSE).relations:
        service.set_relation_status(
            COURSE, relation.relation_id, RelationStatus.CONFIRMED, actor=actor
        )


def test_full_flow_with_mock_chunks(
    built: KnowledgeGraphService, actor, gold: dict
) -> None:
    pending = built.list_pending(COURSE)
    assert pending.total_points > 30
    assert pending.total_relations > 25
    assert all(
        point.status is KnowledgePointStatus.PENDING_CONFIRMATION
        for point in pending.points
    )

    confirm_everything(built, actor)
    assert built.list_pending(COURSE).total_points == 0
    assert built.list_pending(COURSE).total_relations == 0

    view = built.export_graph(COURSE)
    assert view.nodes and view.edges
    assert view.pending_node_count == 0
    node_names = {node.name for node in view.nodes}
    assert {"递归", "二叉搜索树", "遍历"}.issubset(node_names)
    assert len(gold["concepts"]) >= 30


def test_export_is_frontend_consumable(built: KnowledgeGraphService) -> None:
    payload = json.loads(built.export_graph(COURSE).model_dump_json())
    assert {"courseId", "graphVersion", "nodes", "edges", "generatedAt"} <= set(payload)
    node = payload["nodes"][0]
    assert {"nodeId", "name", "status", "degree", "sourceChunkIds"} <= set(node)
    edge = payload["edges"][0]
    assert {"edgeId", "sourceNodeId", "targetNodeId", "relationType", "symmetric"} <= set(
        edge
    )
    # 布局由前端负责，导出数据不含坐标。
    assert "x" not in node and "position" not in payload


def test_c_and_d_consume_public_service(
    built: KnowledgeGraphService, actor
) -> None:
    confirm_everything(built, actor)

    # C：题目知识点匹配。
    matches = built.match_knowledge_points(COURSE, "二叉搜索树的查找", limit=3)
    assert matches.matches
    assert matches.matches[0].knowledge_point.name in {"二叉搜索树", "二叉排序树"}

    # D：先修路径与子图。
    target = built.match_knowledge_points(COURSE, "深度优先遍历").matches[0].knowledge_point
    report = built.prerequisites(target.knowledge_point_id, max_depth=2)
    assert report.paths
    assert all(path.start_knowledge_point_id == target.knowledge_point_id for path in report.paths)
    subgraph = built.query_subgraph(COURSE, [target.knowledge_point_id], depth=2)
    assert len(subgraph.nodes) > 1


def test_pending_relations_never_enter_formal_queries(
    built: KnowledgeGraphService, actor
) -> None:
    relation = built.store.list_relations(COURSE)[0]
    seed = relation.source_knowledge_point_id

    formal = built.query_subgraph(COURSE, [seed], depth=1)
    assert formal.relations == ()

    # 只确认节点、不确认关系时，正式查询仍然看不到这条关系。
    for point in built.list_pending(COURSE).points:
        built.confirm_knowledge_point(COURSE, point.knowledge_point_id, actor=actor)
    still_formal = built.query_subgraph(COURSE, [seed], depth=1)
    assert all(
        item.status is RelationStatus.CONFIRMED for item in still_formal.relations
    )
    assert relation.relation_id not in {item.relation_id for item in still_formal.relations}


def test_rebuild_after_confirmation_keeps_counts(
    built: KnowledgeGraphService, mock_chunks, actor
) -> None:
    confirm_everything(built, actor)
    points_before = built.store.point_count(COURSE)
    relations_before = built.store.relation_count(COURSE)
    ids_before = {point.knowledge_point_id for point in built.store.list_points(COURSE)}
    version_before = built.store.current_version(COURSE)

    second = built.build_graph(mock_chunks)
    assert second.graph_version == f"v{int(version_before[1:]) + 1}"
    assert built.store.point_count(COURSE) == points_before
    assert built.store.relation_count(COURSE) == relations_before
    assert {point.knowledge_point_id for point in built.store.list_points(COURSE)} == ids_before
    assert built.list_pending(COURSE).total_points == 0


def test_graph_rag_evidence_with_sources(built: KnowledgeGraphService, actor) -> None:
    confirm_everything(built, actor)
    evidence = built.find_evidence(COURSE, "二叉搜索树和遍历的关系", max_depth=2)
    assert evidence.seed_knowledge_point_ids
    assert evidence.nodes
    assert evidence.paths
    assert all(node.source_chunk_ids for node in evidence.nodes)
    payload = json.loads(evidence.model_dump_json())
    assert {"evidenceId", "nodes", "relations", "paths", "relevances"} <= set(payload)


def test_revisions_are_listed_after_corrections(
    built: KnowledgeGraphService, actor
) -> None:
    confirm_everything(built, actor)
    revisions = built.list_revisions(COURSE)
    assert len(revisions) >= 30
    assert all(
        revision.graph_version_after == revision.graph_version_before
        or int(revision.graph_version_after[1:]) > int(revision.graph_version_before[1:])
        for revision in revisions
    )
    first = revisions[0]
    assert first.before is not None and first.after is not None
    assert first.actor.user_id == "teacher-001"


def test_alias_lookup_resolves_single_node(built: KnowledgeGraphService) -> None:
    matches = built.store.find_points(COURSE, norm.name_key("BST"))
    assert len(matches) == 1
    assert matches[0].name == "二叉搜索树"
