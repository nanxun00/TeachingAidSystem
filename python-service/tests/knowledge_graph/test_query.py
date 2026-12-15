"""图谱查询：可见性、子图、先修/后继路径与导出。"""

from __future__ import annotations

import pytest

from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.errors import GraphNotFoundError
from app.modules.knowledge_graph.schemas import (
    KnowledgePointStatus,
    RelationStatus,
    RelationType,
)
from app.modules.knowledge_graph.service import KnowledgeGraphService
from app.modules.knowledge_graph.settings import KnowledgeGraphSettings
from tests.knowledge_graph.conftest import FixedClock


def point_id(service: KnowledgeGraphService, name: str) -> str:
    matches = service.store.find_points("course-ds-demo", norm.name_key(name))
    assert matches, f"missing knowledge point: {name}"
    return matches[0].knowledge_point_id


@pytest.fixture()
def confirmed_service(
    store, auto_confirm_settings: KnowledgeGraphSettings, fixed_clock: FixedClock, mock_chunks
) -> KnowledgeGraphService:
    service = KnowledgeGraphService(
        store=store, settings=auto_confirm_settings, clock=fixed_clock
    )
    service.build_graph(mock_chunks)
    return service


def test_pending_data_is_hidden_by_default(
    service: KnowledgeGraphService, mock_chunks
) -> None:
    service.build_graph(mock_chunks)
    seed = point_id(service, "遍历")

    hidden = service.query_subgraph("course-ds-demo", [seed], depth=1)
    assert hidden.pending_included is False
    assert hidden.relations == ()
    assert hidden.nodes == ()

    visible = service.query_subgraph("course-ds-demo", [seed], depth=1, include_pending=True)
    assert visible.pending_included is True
    assert seed in {node.knowledge_point_id for node in visible.nodes}
    assert visible.relations


def test_confirmed_subgraph_expands_with_depth(confirmed_service: KnowledgeGraphService) -> None:
    seed = point_id(confirmed_service, "遍历")
    depth_zero = confirmed_service.query_subgraph("course-ds-demo", [seed], depth=0)
    depth_one = confirmed_service.query_subgraph("course-ds-demo", [seed], depth=1)
    depth_two = confirmed_service.query_subgraph("course-ds-demo", [seed], depth=2)

    assert len(depth_zero.nodes) == 1
    assert len(depth_one.nodes) > len(depth_zero.nodes)
    assert len(depth_two.nodes) >= len(depth_one.nodes)
    assert depth_one.requested_depth == 1
    assert all(node.status is KnowledgePointStatus.CONFIRMED for node in depth_one.nodes)
    assert all(
        relation.status is RelationStatus.CONFIRMED for relation in depth_one.relations
    )


def test_relation_type_filter(confirmed_service: KnowledgeGraphService) -> None:
    seed = point_id(confirmed_service, "遍历")
    contains_only = confirmed_service.query_subgraph(
        "course-ds-demo", [seed], depth=1, relation_types=[RelationType.CONTAINS]
    )
    assert contains_only.relations
    assert all(
        relation.relation_type is RelationType.CONTAINS
        for relation in contains_only.relations
    )
    parallel_only = confirmed_service.query_subgraph(
        "course-ds-demo", [seed], depth=1, relation_types=[RelationType.PARALLEL]
    )
    assert parallel_only.relations == ()


def test_subgraph_respects_node_budget(confirmed_service: KnowledgeGraphService) -> None:
    seed = point_id(confirmed_service, "遍历")
    limited = confirmed_service.query_subgraph(
        "course-ds-demo", [seed], depth=2, max_nodes=3
    )
    assert len(limited.nodes) <= 3
    assert limited.truncated is True


def test_prerequisites_follow_incoming_edges(confirmed_service: KnowledgeGraphService) -> None:
    target = point_id(confirmed_service, "二叉搜索树")
    report = confirmed_service.prerequisites(target, max_depth=2)
    assert report.direction == "PREREQUISITE"
    names = {node.name for node in report.nodes}
    assert "二叉树" in names
    assert report.paths
    path = report.paths[0]
    assert path.start_knowledge_point_id == target
    assert len(path.knowledge_point_ids) == len(path.relation_ids) + 1


def test_successors_follow_outgoing_edges(confirmed_service: KnowledgeGraphService) -> None:
    source = point_id(confirmed_service, "二叉树")
    report = confirmed_service.successors(source, max_depth=2)
    names = {node.name for node in report.nodes}
    assert "二叉搜索树" in names
    assert source in {node.knowledge_point_id for node in report.nodes}


def test_cross_chapter_prerequisites(confirmed_service: KnowledgeGraphService) -> None:
    report = confirmed_service.prerequisites(point_id(confirmed_service, "深度优先遍历"))
    names = {node.name for node in report.nodes}
    assert "栈" in names


def test_unknown_seed_raises(confirmed_service: KnowledgeGraphService) -> None:
    with pytest.raises(GraphNotFoundError):
        confirmed_service.query_subgraph("course-ds-demo", ["kp_missing"], depth=1)
    with pytest.raises(GraphNotFoundError):
        confirmed_service.get_knowledge_point("kp_missing")


def test_subgraph_reports_current_version(confirmed_service: KnowledgeGraphService) -> None:
    seed = point_id(confirmed_service, "遍历")
    result = confirmed_service.query_subgraph("course-ds-demo", [seed], depth=1)
    assert result.graph_version == confirmed_service.store.current_version("course-ds-demo")


def test_shortest_path_between_points(confirmed_service: KnowledgeGraphService) -> None:
    recursive = point_id(confirmed_service, "递归")
    traverse = point_id(confirmed_service, "遍历")
    path = confirmed_service.find_path(recursive, traverse)
    assert path is not None
    assert path.start_knowledge_point_id == recursive
    assert path.end_knowledge_point_id == traverse
    assert len(path.knowledge_point_ids) == len(path.relation_ids) + 1
    assert confirmed_service.find_path(recursive, recursive) is not None
    assert (
        confirmed_service.find_path(recursive, traverse, max_depth=0) is None
    )


def test_list_knowledge_points_filters(confirmed_service: KnowledgeGraphService) -> None:
    points = confirmed_service.list_knowledge_points("course-ds-demo")
    assert points and all(point.status is KnowledgePointStatus.CONFIRMED for point in points)
    chapter_points = confirmed_service.list_knowledge_points(
        "course-ds-demo", chapter_id="ch-recursion"
    )
    assert all(point.chapter_id == "ch-recursion" for point in chapter_points)


def test_pending_filter_by_confidence(service: KnowledgeGraphService, mock_chunks) -> None:
    service.build_graph(mock_chunks)
    high = service.list_pending("course-ds-demo", min_confidence=0.9)
    all_items = service.list_pending("course-ds-demo")
    assert high.total_points <= all_items.total_points
    assert all((point.confidence or 0.0) >= 0.9 for point in high.points)
    chapter = service.list_pending("course-ds-demo", chapter_id="ch-tree")
    assert all(point.chapter_id == "ch-tree" for point in chapter.points)


def test_export_returns_renderable_nodes_and_edges(
    confirmed_service: KnowledgeGraphService,
) -> None:
    view = confirmed_service.export_graph("course-ds-demo")
    assert view.nodes and view.edges
    node_ids = {node.node_id for node in view.nodes}
    for edge in view.edges:
        assert edge.source_node_id in node_ids
        assert edge.target_node_id in node_ids
    degrees = {node.node_id: node.degree for node in view.nodes if node.degree}
    assert degrees
    assert view.pending_node_count == 0
    assert view.truncated is False


def test_export_can_hide_pending(service: KnowledgeGraphService, mock_chunks) -> None:
    service.build_graph(mock_chunks)
    with_pending = service.export_graph("course-ds-demo")
    without_pending = service.export_graph("course-ds-demo", include_pending=False)
    assert with_pending.nodes and with_pending.pending_node_count > 0
    assert without_pending.nodes == ()
    assert without_pending.edges == ()


def test_export_filters_by_chapter(confirmed_service: KnowledgeGraphService) -> None:
    view = confirmed_service.export_graph("course-ds-demo", chapter_id="ch-recursion")
    assert view.nodes
    assert all(node.chapter_id == "ch-recursion" for node in view.nodes)


def test_export_keeps_source_chunk_ids(confirmed_service: KnowledgeGraphService) -> None:
    view = confirmed_service.export_graph("course-ds-demo")
    assert all(node.source_chunk_ids for node in view.nodes)
    assert all(edge.source_chunk_ids for edge in view.edges)
