"""Neo4j 适配器：语句构造、参数映射与结果解析。

本文件不连接真实 Neo4j 实例：仓库没有既存连接配置、驱动依赖或可用实例，因此
验证范围限于 Cypher 构造、参数正确性和文档往返解析。真实实例联调与索引脚本
在模块文档的“未验证项”中单独记录。
"""

from __future__ import annotations

import json

import pytest

from app.modules.knowledge_graph.errors import GraphValidationError
from app.modules.knowledge_graph.schemas import (
    CorrectionActor,
    GraphRevision,
    RelationStatus,
    RelationType,
)
from app.modules.knowledge_graph.service import create_neo4j_store
from app.modules.knowledge_graph.settings import KnowledgeGraphSettings
from app.modules.knowledge_graph.storage.base import GraphStore
from app.modules.knowledge_graph.storage.neo4j import (
    SCHEMA_STATEMENTS,
    Neo4jGraphStore,
    initialize_schema,
)
from tests.knowledge_graph.conftest import FIXED_NOW, make_point, make_relation


class RecordingExecutor:
    """记录 Cypher 与参数并返回预设行，替代真实驱动。"""

    def __init__(self, rows: list[dict] | None = None) -> None:
        self.rows = rows or []
        self.calls: list[tuple[str, str, dict]] = []

    def execute_write(self, query: str, parameters: dict) -> list[dict]:
        self.calls.append(("write", query, dict(parameters)))
        return self.rows

    def execute_read(self, query: str, parameters: dict) -> list[dict]:
        self.calls.append(("read", query, dict(parameters)))
        return self.rows

    @property
    def last(self) -> tuple[str, str, dict]:
        return self.calls[-1]


def test_store_satisfies_protocol() -> None:
    assert isinstance(Neo4jGraphStore(RecordingExecutor()), GraphStore)


def test_upsert_point_writes_index_keys_and_document() -> None:
    executor = RecordingExecutor()
    store = Neo4jGraphStore(executor)
    store.upsert_point(
        make_point(name="二叉搜索树", aliases=("BST",), chapter_id="ch-tree")
    )
    mode, query, parameters = executor.last
    assert mode == "write"
    assert "MERGE (p:KnowledgePoint {knowledgePointId: $knowledgePointId})" in query
    assert parameters["name"] == "二叉搜索树"
    assert parameters["chapterId"] == "ch-tree"
    assert sorted(parameters["nameKeys"]) == sorted(["二叉搜索树", "bst"])
    assert json.loads(parameters["document"])["knowledgePointId"] == "kp_test"
    assert parameters["courseId"] == "course-ds-demo"


def test_schema_statements_cover_constraints_and_indexes() -> None:
    joined = "\n".join(SCHEMA_STATEMENTS)
    assert "REQUIRE p.knowledgePointId IS UNIQUE" in joined
    assert "ON (p.courseId)" in joined
    assert "ON (p.chapterId)" in joined
    assert "ON (r.relationType)" in joined
    assert "REQUIRE v.courseId IS UNIQUE" in joined

    executor = RecordingExecutor()
    executed = initialize_schema(executor)
    assert executed == SCHEMA_STATEMENTS
    assert len(executor.calls) == len(SCHEMA_STATEMENTS)
    assert all(call[0] == "write" for call in executor.calls)


def test_get_point_parses_document() -> None:
    point = make_point()
    executor = RecordingExecutor([{"document": point.model_dump_json()}])
    store = Neo4jGraphStore(executor)
    loaded = store.get_point(point.knowledge_point_id)
    assert loaded is not None
    assert loaded.name == point.name
    assert loaded.source_chunk_ids == point.source_chunk_ids
    assert "MATCH (p:KnowledgePoint {knowledgePointId: $knowledgePointId})" in executor.last[1]


def test_get_point_returns_none_without_rows() -> None:
    assert Neo4jGraphStore(RecordingExecutor()).get_point("kp_missing") is None


def test_find_points_uses_name_key_list() -> None:
    point = make_point()
    executor = RecordingExecutor([{"document": point.model_dump_json()}])
    store = Neo4jGraphStore(executor)
    found = store.find_points("course-ds-demo", "递归")
    assert [item.knowledge_point_id for item in found] == ["kp_test"]
    assert executor.last[2] == {"courseId": "course-ds-demo", "nameKey": "递归"}
    assert "WHERE $nameKey IN p.nameKeys" in executor.last[1]


def test_upsert_relation_requires_endpoints() -> None:
    executor = RecordingExecutor([])
    store = Neo4jGraphStore(executor)
    with pytest.raises(GraphValidationError):
        store.upsert_relation(make_relation())
    assert "MERGE (source)-[relation:KNOWLEDGE_RELATION" in executor.last[1]


def test_upsert_relation_maps_parameters() -> None:
    executor = RecordingExecutor([{"relationId": "rel_test"}])
    store = Neo4jGraphStore(executor)
    relation = make_relation(status=RelationStatus.CONFIRMED)
    store.upsert_relation(relation)
    _, query, parameters = executor.last
    assert parameters["relationType"] == RelationType.PREREQUISITE.value
    assert parameters["status"] == "CONFIRMED"
    assert json.loads(parameters["document"])["relationId"] == "rel_test"
    assert "MATCH (target:KnowledgePoint {knowledgePointId: $targetKnowledgePointId})" in query


def test_neighbors_builds_direction_patterns() -> None:
    executor = RecordingExecutor([])
    store = Neo4jGraphStore(executor)

    store.neighbors("kp_a", direction="out")
    assert "]->(:KnowledgePoint)" in executor.last[1]

    store.neighbors("kp_a", direction="in")
    assert "<-[relation:KNOWLEDGE_RELATION]-" in executor.last[1]

    store.neighbors(
        "kp_a",
        direction="both",
        relation_types=(RelationType.PREREQUISITE,),
        statuses=(RelationStatus.CONFIRMED,),
    )
    _, query, parameters = executor.last
    assert "relation.relationType IN $relationTypes" in query
    assert "relation.status IN $statuses" in query
    assert parameters["relationTypes"] == ["PREREQUISITE"]
    assert parameters["statuses"] == ["CONFIRMED"]


def test_neighbors_parses_documents() -> None:
    relation = make_relation()
    executor = RecordingExecutor([{"document": relation.model_dump_json()}])
    store = Neo4jGraphStore(executor)
    found = store.neighbors("kp_a", direction="both")
    assert [item.relation_id for item in found] == ["rel_test"]


def test_version_bump_and_current_version() -> None:
    executor = RecordingExecutor([{"version": 3}])
    store = Neo4jGraphStore(executor)
    assert store.bump_version("course-ds-demo") == "v3"
    assert "ON MATCH SET v.version = v.version + 1" in executor.last[1]

    assert Neo4jGraphStore(RecordingExecutor([{"version": 7}])).current_version(
        "course-ds-demo"
    ) == "v7"
    assert Neo4jGraphStore(RecordingExecutor([])).current_version("course-ds-demo") == "v0"


def test_version_bump_without_row_raises() -> None:
    with pytest.raises(GraphValidationError):
        Neo4jGraphStore(RecordingExecutor([])).bump_version("course-ds-demo")


def test_remove_relation_checks_existence() -> None:
    relation = make_relation()
    executor = RecordingExecutor([{"document": relation.model_dump_json()}])
    store = Neo4jGraphStore(executor)
    assert store.remove_relation(relation.relation_id) is True
    assert executor.last[0] == "write"
    assert "DELETE relation" in executor.last[1]
    assert Neo4jGraphStore(RecordingExecutor([])).remove_relation("rel_missing") is False


def test_append_revision_uses_idempotency_variant() -> None:
    revision = GraphRevision(
        revision_id="rv_1",
        course_id="course-ds-demo",
        kind="UPDATE_POINT",
        graph_version_before="v1",
        graph_version_after="v2",
        actor=CorrectionActor(user_id="teacher-001"),
        before={"knowledgePoint": None},
        after={"knowledgePoint": None},
        affected_knowledge_point_ids=("kp_test",),
        occurred_at=FIXED_NOW,
        idempotency_key="key-1",
    )
    executor = RecordingExecutor()
    store = Neo4jGraphStore(executor)
    store.append_revision(revision)
    assert "idempotencyKey: $idempotencyKey" in executor.last[1]
    assert executor.last[2]["idempotencyKey"] == "key-1"

    without_key = revision.model_copy(update={"idempotency_key": None})
    store.append_revision(without_key)
    assert "idempotencyKey" not in executor.last[2]


def test_list_revisions_parses_documents() -> None:
    revision = GraphRevision(
        revision_id="rv_1",
        course_id="course-ds-demo",
        kind="DISABLE_POINT",
        graph_version_before="v1",
        graph_version_after="v2",
        actor=CorrectionActor(user_id="teacher-001"),
        before={"knowledgePoint": None},
        after={"knowledgePoint": None},
        affected_knowledge_point_ids=("kp_test",),
        occurred_at=FIXED_NOW,
    )
    executor = RecordingExecutor([{"document": revision.model_dump_json()}])
    store = Neo4jGraphStore(executor)
    revisions = store.list_revisions("course-ds-demo")
    assert [item.revision_id for item in revisions] == ["rv_1"]
    assert store.find_revision_by_idempotency_key("course-ds-demo", "key-1") is not None


def test_create_neo4j_store_requires_complete_settings() -> None:
    with pytest.raises(GraphValidationError):
        create_neo4j_store(KnowledgeGraphSettings())
    with pytest.raises(GraphValidationError):
        create_neo4j_store(KnowledgeGraphSettings(neo4j_uri="bolt://localhost:7687"))
