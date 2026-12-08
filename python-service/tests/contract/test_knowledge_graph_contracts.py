"""知识图谱模块的跨模块契约测试。

覆盖任务书第 8 节要求的三条链：A 的 `DocumentChunk` 能被 B 消费；B 的
`KnowledgePoint` / `KnowledgeRelation` 能被 C、D 消费；`GraphEvidence` 能表达
路径和来源。字段名以 `docs/contracts/python-data.md` 第 4 节为准（camelCase）。
"""

from __future__ import annotations

import json

import pytest

from app.contracts.resources import DocumentChunk
from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.schemas import (
    CorrectionActor,
    KnowledgePoint,
    KnowledgePointStatus,
    KnowledgeRelation,
    RelationStatus,
    RelationType,
)
from app.modules.knowledge_graph.service import KnowledgeGraphService
from app.modules.knowledge_graph.settings import KnowledgeGraphSettings
from tests.knowledge_graph.conftest import (
    FIXED_NOW,
    FixedClock,
    assemble_chunks,
    load_corpus,
)

COURSE = "course-ds-demo"


def _service() -> KnowledgeGraphService:
    return KnowledgeGraphService(
        settings=KnowledgeGraphSettings(), clock=FixedClock(FIXED_NOW)
    )


def _assembled() -> list[DocumentChunk]:
    return assemble_chunks(load_corpus())


@pytest.fixture()
def built() -> KnowledgeGraphService:
    service = _service()
    service.build_graph(_assembled())
    actor = CorrectionActor(user_id="teacher-001", request_id="req-contract")
    pending = service.list_pending(COURSE)
    for point in pending.points:
        service.confirm_knowledge_point(COURSE, point.knowledge_point_id, actor=actor)
    for relation in service.list_pending(COURSE).relations:
        service.set_relation_status(
            COURSE, relation.relation_id, RelationStatus.CONFIRMED, actor=actor
        )
    return service


def test_a_document_chunk_contract_is_consumed() -> None:
    """A 提供的标准文档块可以直接驱动 B 的抽取与构建。"""
    chunks = _assembled()
    assert all(isinstance(chunk, DocumentChunk) for chunk in chunks)
    service = _service()
    result = service.build_graph(chunks)
    assert result.point_count > 0
    assert result.chunks_processed == len(chunks)
    assert service.store.point_count(COURSE) == result.point_count


def test_knowledge_point_payload_matches_contract(built: KnowledgeGraphService) -> None:
    point = built.store.list_points(COURSE)[0]
    payload = json.loads(point.model_dump_json())
    assert set(
        [
            "knowledgePointId",
            "courseId",
            "name",
            "description",
            "chapterId",
            "weight",
            "confidence",
            "status",
            "sourceChunkIds",
            "graphVersion",
            "createdAt",
            "updatedAt",
        ]
    ).issubset(payload)
    assert payload["status"] in {item.value for item in KnowledgePointStatus}
    assert KnowledgePoint.model_validate_json(point.model_dump_json()) == point


def test_knowledge_relation_payload_matches_contract(built: KnowledgeGraphService) -> None:
    relation = built.store.list_relations(COURSE)[0]
    payload = json.loads(relation.model_dump_json())
    assert set(
        [
            "relationId",
            "courseId",
            "sourceKnowledgePointId",
            "targetKnowledgePointId",
            "relationType",
            "confidence",
            "sourceChunkIds",
            "graphVersion",
            "status",
        ]
    ).issubset(payload)
    assert payload["relationType"] in {item.value for item in RelationType}
    assert payload["status"] in {item.value for item in RelationStatus}
    assert KnowledgeRelation.model_validate_json(relation.model_dump_json()) == relation


def test_stored_graph_uses_only_canonical_directions(built: KnowledgeGraphService) -> None:
    """`SUCCESSOR`/`PART_OF` 只作为输入写法，图上不应存在这两种边。"""
    stored_types = {relation.relation_type for relation in built.store.list_relations(COURSE)}
    assert RelationType.SUCCESSOR not in stored_types
    assert RelationType.PART_OF not in stored_types
    for relation in built.store.list_relations(COURSE):
        assert relation.direction == "SOURCE_TO_TARGET"


def test_confirmed_relations_are_traceable_to_chunks(built: KnowledgeGraphService) -> None:
    points = built.store.list_points(COURSE)
    relations = built.store.list_relations(COURSE)
    assert points and relations
    assert all(point.source_chunk_ids for point in points if point.status is KnowledgePointStatus.CONFIRMED)
    assert all(relation.source_chunk_ids for relation in relations)
    for point in points:
        for reference in point.source_references:
            assert reference.chunk_id and reference.document_id and reference.resource_id
            assert reference.source_locator is not None


def test_graph_evidence_expresses_paths_and_sources(built: KnowledgeGraphService) -> None:
    evidence = built.find_evidence(COURSE, "二叉搜索树与二叉树的关系", max_depth=2)
    payload = json.loads(evidence.model_dump_json())
    assert {"evidenceId", "query", "seedKnowledgePointIds", "nodes", "relations", "paths"} <= set(
        payload
    )
    assert payload["paths"], "GraphRAG 证据必须能给出关系路径"
    for path in payload["paths"]:
        assert len(path["knowledgePointIds"]) == len(path["relationIds"]) + 1
        assert path["relationTypes"]
    node_ids = {node["knowledgePointId"] for node in payload["nodes"]}
    for node in payload["nodes"]:
        assert node["sourceChunkIds"], "证据节点必须能追溯到来源块"
    assert node_ids


def test_export_is_consumable_by_frontend(built: KnowledgeGraphService) -> None:
    view = built.export_graph(COURSE)
    payload = json.loads(view.model_dump_json())
    assert {"courseId", "graphVersion", "nodes", "edges", "generatedAt"} <= set(payload)
    node_ids = {node["nodeId"] for node in payload["nodes"]}
    for edge in payload["edges"]:
        assert edge["sourceNodeId"] in node_ids
        assert edge["targetNodeId"] in node_ids
        assert edge["relationType"] in {item.value for item in RelationType}
        assert "symmetric" in edge
    for node in payload["nodes"]:
        assert {"status", "degree", "pendingRelationCount"} <= set(node)


def test_pending_data_is_flagged_and_separated(built: KnowledgeGraphService) -> None:
    """教师未确认的数据不能无提示地进入正式查询。"""
    assert built.list_pending(COURSE).total_points == 0
    point = built.store.list_points(COURSE)[0]
    # 新建一条待确认关系，验证它默认不可见。
    other = [
        candidate
        for candidate in built.store.list_points(COURSE)
        if candidate.knowledge_point_id != point.knowledge_point_id
    ][0]
    built.add_relation(
        COURSE,
        point.knowledge_point_id,
        other.knowledge_point_id,
        RelationType.RELATED,
        actor=built.list_revisions(COURSE)[0].actor,
        reason="契约测试：待确认关系默认不可见",
    )
    formal = built.list_relations(COURSE)
    assert all(relation.status is RelationStatus.CONFIRMED for relation in formal)
    pending = built.list_pending(COURSE)
    assert pending.total_relations >= 1


def test_course_scope_is_enforced(built: KnowledgeGraphService) -> None:
    point = built.store.list_points(COURSE)[0]
    with pytest.raises(Exception):
        built.get_knowledge_point(
            point.knowledge_point_id, course_id="course-other"
        )
    assert built.match_knowledge_points("course-other", "递归").matches == ()


def test_alias_lookup_is_stable(built: KnowledgeGraphService) -> None:
    matches = built.store.find_points(COURSE, norm.name_key("BST"))
    assert len(matches) == 1
    assert matches[0].name == "二叉搜索树"
