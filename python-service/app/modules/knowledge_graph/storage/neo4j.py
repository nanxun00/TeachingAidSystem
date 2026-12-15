"""Neo4j 图存储适配器。

仓库已把 Neo4j 定为知识图谱的存储方向，但当前既没有既存的连接配置，也没有
`neo4j` 驱动依赖或可用实例。为避免在没有依赖审批和实例的情况下引入新依赖，
本适配器：

- 不修改 `pyproject.toml`；驱动按需导入，缺失时给出明确错误；
- 把 Cypher 与参数集中在常量与私有方法中，可用录制型替身验证语句和参数；
- 节点与边各保存一份序列化文档，同时冗余可索引属性，保证读写与内存实现一致。

验证范围仅限语句构造、参数映射和结果解析，未与真实实例联调；正式接入前需要
负责人确认驱动依赖、索引与约束脚本以及部署参数。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Final, Protocol, runtime_checkable

from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.errors import GraphValidationError
from app.modules.knowledge_graph.schemas import (
    GraphRevision,
    KnowledgePoint,
    KnowledgePointStatus,
    KnowledgeRelation,
    RelationStatus,
    RelationType,
)
from app.modules.knowledge_graph.storage.base import NeighborDirection

_UPSERT_POINT: Final = """
MERGE (p:KnowledgePoint {knowledgePointId: $knowledgePointId})
SET p.courseId = $courseId,
    p.name = $name,
    p.chapterId = $chapterId,
    p.status = $status,
    p.graphVersion = $graphVersion,
    p.nameKeys = $nameKeys,
    p.document = $document
RETURN p.knowledgePointId AS knowledgePointId
"""

_UPSERT_RELATION: Final = """
MATCH (source:KnowledgePoint {knowledgePointId: $sourceKnowledgePointId})
MATCH (target:KnowledgePoint {knowledgePointId: $targetKnowledgePointId})
MERGE (source)-[relation:KNOWLEDGE_RELATION {relationId: $relationId}]->(target)
SET relation.courseId = $courseId,
    relation.relationType = $relationType,
    relation.status = $status,
    relation.graphVersion = $graphVersion,
    relation.document = $document
RETURN relation.relationId AS relationId
"""

_SELECT_POINT: Final = """
MATCH (p:KnowledgePoint {knowledgePointId: $knowledgePointId})
RETURN p.document AS document
"""

_SELECT_COURSE_POINTS: Final = """
MATCH (p:KnowledgePoint {courseId: $courseId})
RETURN p.document AS document
ORDER BY p.knowledgePointId
"""

_SELECT_POINTS_BY_KEY: Final = """
MATCH (p:KnowledgePoint {courseId: $courseId})
WHERE $nameKey IN p.nameKeys
RETURN p.document AS document
ORDER BY p.knowledgePointId
"""

_SELECT_RELATION: Final = """
MATCH ()-[relation:KNOWLEDGE_RELATION {relationId: $relationId}]->()
RETURN relation.document AS document
"""

_DELETE_RELATION: Final = """
MATCH ()-[relation:KNOWLEDGE_RELATION {relationId: $relationId}]->()
DELETE relation
"""

_SELECT_COURSE_RELATIONS: Final = """
MATCH ()-[relation:KNOWLEDGE_RELATION {courseId: $courseId}]->()
RETURN relation.document AS document
ORDER BY relation.relationId
"""

_BUMP_VERSION: Final = """
MERGE (v:GraphVersion {courseId: $courseId})
ON CREATE SET v.version = 1
ON MATCH SET v.version = v.version + 1
RETURN v.version AS version
"""

_SELECT_VERSION: Final = """
MATCH (v:GraphVersion {courseId: $courseId})
RETURN v.version AS version
"""

_APPEND_REVISION: Final = """
CREATE (revision:GraphRevision {
    revisionId: $revisionId,
    courseId: $courseId,
    occurredAt: $occurredAt,
    document: $document
})
RETURN revision.revisionId AS revisionId
"""

_APPEND_REVISION_WITH_KEY: Final = """
CREATE (revision:GraphRevision {
    revisionId: $revisionId,
    courseId: $courseId,
    occurredAt: $occurredAt,
    idempotencyKey: $idempotencyKey,
    document: $document
})
RETURN revision.revisionId AS revisionId
"""

_SELECT_COURSE_REVISIONS: Final = """
MATCH (revision:GraphRevision {courseId: $courseId})
RETURN revision.document AS document
ORDER BY revision.occurredAt
"""

_SELECT_REVISION_BY_KEY: Final = """
MATCH (revision:GraphRevision {courseId: $courseId, idempotencyKey: $idempotencyKey})
RETURN revision.document AS document
LIMIT 1
"""

_ZERO_VERSION: Final = "v0"

# Neo4j 5 语法的约束与索引；尚未在真实实例上执行过，接入前需负责人确认版本。
SCHEMA_STATEMENTS: Final[tuple[str, ...]] = (
    "CREATE CONSTRAINT knowledge_point_id_unique IF NOT EXISTS "
    "FOR (p:KnowledgePoint) REQUIRE p.knowledgePointId IS UNIQUE",
    "CREATE INDEX knowledge_point_course IF NOT EXISTS "
    "FOR (p:KnowledgePoint) ON (p.courseId)",
    "CREATE INDEX knowledge_point_chapter IF NOT EXISTS "
    "FOR (p:KnowledgePoint) ON (p.chapterId)",
    "CREATE INDEX knowledge_point_status IF NOT EXISTS "
    "FOR (p:KnowledgePoint) ON (p.status)",
    "CREATE INDEX knowledge_relation_course IF NOT EXISTS "
    "FOR ()-[r:KNOWLEDGE_RELATION]-() ON (r.courseId)",
    "CREATE INDEX knowledge_relation_type IF NOT EXISTS "
    "FOR ()-[r:KNOWLEDGE_RELATION]-() ON (r.relationType)",
    "CREATE CONSTRAINT graph_version_course_unique IF NOT EXISTS "
    "FOR (v:GraphVersion) REQUIRE v.courseId IS UNIQUE",
    "CREATE INDEX graph_revision_course IF NOT EXISTS "
    "FOR (rv:GraphRevision) ON (rv.courseId)",
)


def initialize_schema(executor: CypherExecutor) -> tuple[str, ...]:
    """创建约束与索引，返回已执行的语句，便于部署脚本记录。"""
    for statement in SCHEMA_STATEMENTS:
        executor.execute_write(statement, {})
    return SCHEMA_STATEMENTS


@runtime_checkable
class CypherExecutor(Protocol):
    """执行只读/只写 Cypher 的最小端口，便于用替身验证语句。"""

    def execute_write(
        self, query: str, parameters: Mapping[str, Any]
    ) -> Sequence[Mapping[str, Any]]:
        ...

    def execute_read(
        self, query: str, parameters: Mapping[str, Any]
    ) -> Sequence[Mapping[str, Any]]:
        ...


class Neo4jDriverExecutor:
    """官方驱动的薄包装：按需导入驱动并按数据库名创建事务。"""

    def __init__(
        self, *, uri: str, user: str, password: str, database: str | None = None
    ) -> None:
        try:
            from neo4j import GraphDatabase
        except ModuleNotFoundError as error:  # pragma: no cover - 依赖缺失分支
            raise GraphValidationError(
                "neo4j driver is not installed; add the approved dependency before use"
            ) from error
        self._database = database
        self._driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self) -> None:  # pragma: no cover - 需要真实驱动
        self._driver.close()

    @staticmethod
    def _records(result: Any) -> list[dict[str, Any]]:
        return [dict(record) for record in result]

    def execute_write(
        self, query: str, parameters: Mapping[str, Any]
    ) -> Sequence[Mapping[str, Any]]:  # pragma: no cover - 需要真实实例
        with self._driver.session(database=self._database) as session:
            return session.execute_write(lambda tx: self._records(tx.run(query, parameters)))

    def execute_read(
        self, query: str, parameters: Mapping[str, Any]
    ) -> Sequence[Mapping[str, Any]]:  # pragma: no cover - 需要真实实例
        with self._driver.session(database=self._database) as session:
            return session.execute_read(lambda tx: self._records(tx.run(query, parameters)))


def _documents(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    return [str(row["document"]) for row in rows if row.get("document") is not None]


class Neo4jGraphStore:
    """把 `GraphStore` 端口映射为 Cypher 读写。"""

    def __init__(self, executor: CypherExecutor) -> None:
        self._executor = executor

    def current_version(self, course_id: str) -> str:
        rows = self._executor.execute_read(_SELECT_VERSION, {"courseId": course_id})
        for row in rows:
            if row.get("version") is not None:
                return f"v{int(row['version'])}"
        return _ZERO_VERSION

    def bump_version(self, course_id: str) -> str:
        rows = self._executor.execute_write(_BUMP_VERSION, {"courseId": course_id})
        for row in rows:
            if row.get("version") is not None:
                return f"v{int(row['version'])}"
        raise GraphValidationError("neo4j did not return a graph version")

    def get_point(self, knowledge_point_id: str) -> KnowledgePoint | None:
        rows = self._executor.execute_read(
            _SELECT_POINT, {"knowledgePointId": knowledge_point_id}
        )
        documents = _documents(rows)
        return KnowledgePoint.model_validate_json(documents[0]) if documents else None

    def list_points(self, course_id: str) -> Sequence[KnowledgePoint]:
        rows = self._executor.execute_read(_SELECT_COURSE_POINTS, {"courseId": course_id})
        return [KnowledgePoint.model_validate_json(document) for document in _documents(rows)]

    def find_points(self, course_id: str, name_key: str) -> Sequence[KnowledgePoint]:
        rows = self._executor.execute_read(
            _SELECT_POINTS_BY_KEY, {"courseId": course_id, "nameKey": name_key}
        )
        return [KnowledgePoint.model_validate_json(document) for document in _documents(rows)]

    def upsert_point(self, point: KnowledgePoint) -> KnowledgePoint:
        # 合并/废弃节点仍保存文档，但不进入名称索引，避免遮蔽吸收它的知识点。
        indexed = point.status in (
            KnowledgePointStatus.PENDING_CONFIRMATION,
            KnowledgePointStatus.CONFIRMED,
        )
        name_keys = (
            sorted(
                {
                    norm.name_key(name)
                    for name in (point.name, *point.aliases)
                    if norm.name_key(name)
                }
            )
            if indexed
            else []
        )
        self._executor.execute_write(
            _UPSERT_POINT,
            {
                "knowledgePointId": point.knowledge_point_id,
                "courseId": point.course_id,
                "name": point.name,
                "chapterId": point.chapter_id,
                "status": point.status.value,
                "graphVersion": point.graph_version,
                "nameKeys": name_keys,
                "document": point.model_dump_json(),
            },
        )
        return point

    def get_relation(self, relation_id: str) -> KnowledgeRelation | None:
        rows = self._executor.execute_read(_SELECT_RELATION, {"relationId": relation_id})
        documents = _documents(rows)
        return KnowledgeRelation.model_validate_json(documents[0]) if documents else None

    def list_relations(
        self,
        course_id: str,
        *,
        statuses: Sequence[RelationStatus] | None = None,
    ) -> Sequence[KnowledgeRelation]:
        rows = self._executor.execute_read(
            _SELECT_COURSE_RELATIONS, {"courseId": course_id}
        )
        allowed = set(statuses) if statuses is not None else None
        relations = [
            KnowledgeRelation.model_validate_json(document) for document in _documents(rows)
        ]
        return [
            relation
            for relation in relations
            if allowed is None or relation.status in allowed
        ]

    def upsert_relation(self, relation: KnowledgeRelation) -> KnowledgeRelation:
        rows = self._executor.execute_write(
            _UPSERT_RELATION,
            {
                "relationId": relation.relation_id,
                "courseId": relation.course_id,
                "sourceKnowledgePointId": relation.source_knowledge_point_id,
                "targetKnowledgePointId": relation.target_knowledge_point_id,
                "relationType": relation.relation_type.value,
                "status": relation.status.value,
                "graphVersion": relation.graph_version,
                "document": relation.model_dump_json(),
            },
        )
        if not rows:
            # 端点缺失时 Cypher 的 MATCH 会静默丢弃整条语句，这里显式失败。
            raise GraphValidationError(
                "relation endpoints must exist before the relation is stored"
            )
        return relation

    def remove_relation(self, relation_id: str) -> bool:
        existed = self._executor.execute_read(
            _SELECT_RELATION, {"relationId": relation_id}
        )
        if not existed:
            return False
        self._executor.execute_write(_DELETE_RELATION, {"relationId": relation_id})
        return True

    def neighbors(
        self,
        knowledge_point_id: str,
        *,
        direction: NeighborDirection = "both",
        relation_types: Sequence[RelationType] | None = None,
        statuses: Sequence[RelationStatus] | None = None,
    ) -> Sequence[KnowledgeRelation]:
        if direction == "out":
            pattern = "(p:KnowledgePoint {knowledgePointId: $knowledgePointId})-[relation:KNOWLEDGE_RELATION]->(:KnowledgePoint)"
        elif direction == "in":
            pattern = "(p:KnowledgePoint {knowledgePointId: $knowledgePointId})<-[relation:KNOWLEDGE_RELATION]-(:KnowledgePoint)"
        else:
            pattern = "(p:KnowledgePoint {knowledgePointId: $knowledgePointId})-[relation:KNOWLEDGE_RELATION]-(:KnowledgePoint)"

        conditions: list[str] = []
        parameters: dict[str, Any] = {"knowledgePointId": knowledge_point_id}
        if relation_types is not None:
            conditions.append("relation.relationType IN $relationTypes")
            parameters["relationTypes"] = [item.value for item in relation_types]
        if statuses is not None:
            conditions.append("relation.status IN $statuses")
            parameters["statuses"] = [item.value for item in statuses]

        query = f"MATCH {pattern}\n"
        if conditions:
            query += "WHERE " + " AND ".join(conditions) + "\n"
        query += "RETURN relation.document AS document\nORDER BY relation.relationId"

        rows = self._executor.execute_read(query, parameters)
        return [
            KnowledgeRelation.model_validate_json(document) for document in _documents(rows)
        ]

    def append_revision(self, revision: GraphRevision) -> GraphRevision:
        parameters = {
            "revisionId": revision.revision_id,
            "courseId": revision.course_id,
            "occurredAt": revision.occurred_at.isoformat(),
            "document": revision.model_dump_json(),
        }
        if revision.idempotency_key:
            self._executor.execute_write(
                _APPEND_REVISION_WITH_KEY,
                {**parameters, "idempotencyKey": revision.idempotency_key},
            )
        else:
            self._executor.execute_write(_APPEND_REVISION, parameters)
        return revision

    def list_revisions(self, course_id: str) -> Sequence[GraphRevision]:
        rows = self._executor.execute_read(
            _SELECT_COURSE_REVISIONS, {"courseId": course_id}
        )
        return [GraphRevision.model_validate_json(document) for document in _documents(rows)]

    def find_revision_by_idempotency_key(
        self, course_id: str, idempotency_key: str
    ) -> GraphRevision | None:
        rows = self._executor.execute_read(
            _SELECT_REVISION_BY_KEY,
            {"courseId": course_id, "idempotencyKey": idempotency_key},
        )
        documents = _documents(rows)
        return GraphRevision.model_validate_json(documents[0]) if documents else None
