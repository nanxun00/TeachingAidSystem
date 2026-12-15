"""GraphRAG 证据：种子定位、受限扩展、路径、来源与向量证据透传。"""

from __future__ import annotations

import pytest

from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.errors import GraphNotFoundError
from app.modules.knowledge_graph.schemas import RelationType
from app.modules.knowledge_graph.service import KnowledgeGraphService
from app.modules.knowledge_graph.settings import KnowledgeGraphSettings
from tests.knowledge_graph.conftest import FixedClock


def point_id(service: KnowledgeGraphService, name: str) -> str:
    matches = service.store.find_points("course-ds-demo", norm.name_key(name))
    assert matches, f"missing knowledge point: {name}"
    return matches[0].knowledge_point_id


@pytest.fixture()
def graph(
    store, auto_confirm_settings: KnowledgeGraphSettings, fixed_clock: FixedClock, mock_chunks
) -> KnowledgeGraphService:
    service = KnowledgeGraphService(
        store=store, settings=auto_confirm_settings, clock=fixed_clock
    )
    service.build_graph(mock_chunks)
    return service


def test_seed_matched_by_name(graph: KnowledgeGraphService) -> None:
    evidence = graph.find_evidence("course-ds-demo", "二叉搜索树和递归的关系")
    seeds = set(evidence.seed_knowledge_point_ids)
    assert point_id(graph, "二叉搜索树") in seeds
    assert point_id(graph, "递归") in seeds
    assert evidence.evidence_id.startswith("ev_")
    assert evidence.graph_version == graph.store.current_version("course-ds-demo")


def test_evidence_contains_paths_and_reasons(graph: KnowledgeGraphService) -> None:
    evidence = graph.find_evidence("course-ds-demo", "递归", max_depth=2)
    assert evidence.nodes and evidence.paths and evidence.relevances
    node_ids = {node.knowledge_point_id for node in evidence.nodes}
    for path in evidence.paths:
        assert set(path.knowledge_point_ids) <= node_ids
    seed_relevance = [
        item for item in evidence.relevances if item.relation_hops == 0
    ]
    assert seed_relevance
    assert all(item.reason for item in evidence.relevances)
    assert all(item.score <= 1.0 for item in evidence.relevances)


def test_expansion_budget_truncates(graph: KnowledgeGraphService) -> None:
    evidence = graph.find_evidence(
        "course-ds-demo", "树", max_depth=6, relation_types=[RelationType.CONTAINS]
    )
    assert len(evidence.nodes) <= graph.settings.expansion_max_nodes
    if evidence.truncated:
        assert evidence.warnings


def test_relation_type_filter_in_evidence(graph: KnowledgeGraphService) -> None:
    evidence = graph.find_evidence(
        "course-ds-demo", "遍历", max_depth=1, relation_types=[RelationType.CONTAINS]
    )
    assert evidence.relations
    assert all(
        relation.relation_type is RelationType.CONTAINS for relation in evidence.relations
    )


def test_evidence_keeps_sources(graph: KnowledgeGraphService) -> None:
    evidence = graph.find_evidence("course-ds-demo", "二叉搜索树", max_depth=1)
    assert all(node.source_chunk_ids for node in evidence.nodes)
    assert all(relation.source_chunk_ids for relation in evidence.relations)


def test_explicit_seed_ids_skip_matching(graph: KnowledgeGraphService) -> None:
    seed = point_id(graph, "递归")
    evidence = graph.find_evidence(
        "course-ds-demo", "任意问题文本", seed_ids=[seed], max_depth=1
    )
    assert evidence.seed_knowledge_point_ids == (seed,)
    assert seed in {node.knowledge_point_id for node in evidence.nodes}


def test_unknown_seed_raises(graph: KnowledgeGraphService) -> None:
    with pytest.raises(GraphNotFoundError):
        graph.find_evidence("course-ds-demo", "递归", seed_ids=["kp_missing"])


def test_no_match_returns_empty_evidence_with_warning(
    graph: KnowledgeGraphService,
) -> None:
    evidence = graph.find_evidence("course-ds-demo", "完全不相关的提问")
    assert evidence.nodes == ()
    assert evidence.warnings


def test_retrieval_evidences_are_passed_through(
    graph: KnowledgeGraphService, mock_chunks
) -> None:
    from app.contracts.resources import RetrievalEvidence, SourceLocator

    chunk = mock_chunks[0]
    retrieval = RetrievalEvidence(
        evidence_id="ev-retrieval-1",
        resource_id=chunk.resource_id,
        resource_version=chunk.resource_version,
        chunk_id=chunk.chunk_id,
        content=chunk.content,
        source_locator=SourceLocator(page_start=1),
        retrieval_score=0.91,
        rank=1,
        retrieval_trace_id="trace-1",
    )
    evidence = graph.find_evidence(
        "course-ds-demo", "递归", retrieval_evidences=[retrieval]
    )
    assert [item.evidence_id for item in evidence.retrieval_evidences] == [
        "ev-retrieval-1"
    ]
    assert evidence.retrieval_evidences[0].retrieval_score == 0.91


def test_match_knowledge_points_for_consumers(graph: KnowledgeGraphService) -> None:
    result = graph.match_knowledge_points("course-ds-demo", "递归", limit=3)
    assert result.matches
    top = result.matches[0]
    assert top.knowledge_point.name == "递归"
    assert top.score == 1.0
    assert top.matched_on == "NAME"
    assert result.graph_version


def test_match_respects_pending_visibility(
    service: KnowledgeGraphService, mock_chunks
) -> None:
    service.build_graph(mock_chunks)
    hidden = service.match_knowledge_points("course-ds-demo", "递归")
    assert hidden.matches == ()
    visible = service.match_knowledge_points("course-ds-demo", "递归", include_pending=True)
    assert visible.matches
