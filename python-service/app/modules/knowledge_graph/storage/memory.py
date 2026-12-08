"""内存图存储：离线 PoC 与测试的默认实现。

数据只保存在进程内，重启即失效，也不支持多进程共享。它实现了与 Neo4j 适配器
相同的端口，因此业务编排、查询和 GraphRAG 可以在没有图数据库时完整验证。
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from threading import RLock

from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.schemas import (
    GraphRevision,
    KnowledgePoint,
    KnowledgePointStatus,
    KnowledgeRelation,
    RelationStatus,
    RelationType,
)
from app.modules.knowledge_graph.storage.base import NeighborDirection

_ZERO_VERSION = "v0"
# 只有参与检索的状态进入名称索引；合并/废弃节点保留记录但不再命中名称查找。
_INDEXED_POINT_STATUSES: tuple[KnowledgePointStatus, ...] = (
    KnowledgePointStatus.PENDING_CONFIRMATION,
    KnowledgePointStatus.CONFIRMED,
)


class InMemoryGraphStore:
    """线程安全的最小图存储：节点、边、版本与修订记录。"""

    def __init__(self) -> None:
        self._lock = RLock()
        self._points: dict[str, KnowledgePoint] = {}
        self._relations: dict[str, KnowledgeRelation] = {}
        self._points_by_course: dict[str, set[str]] = defaultdict(set)
        self._relations_by_course: dict[str, set[str]] = defaultdict(set)
        self._point_index: dict[tuple[str, str], set[str]] = defaultdict(set)
        self._out_edges: dict[str, set[str]] = defaultdict(set)
        self._in_edges: dict[str, set[str]] = defaultdict(set)
        self._versions: dict[str, int] = defaultdict(int)
        self._revisions: dict[str, list[GraphRevision]] = defaultdict(list)
        self._idempotency: dict[tuple[str, str], GraphRevision] = {}

    # -- 版本 -------------------------------------------------------------
    def current_version(self, course_id: str) -> str:
        with self._lock:
            return f"v{self._versions[course_id]}"

    def bump_version(self, course_id: str) -> str:
        with self._lock:
            self._versions[course_id] += 1
            return f"v{self._versions[course_id]}"

    # -- 知识点 -----------------------------------------------------------
    def get_point(self, knowledge_point_id: str) -> KnowledgePoint | None:
        with self._lock:
            return self._points.get(knowledge_point_id)

    def list_points(self, course_id: str) -> Sequence[KnowledgePoint]:
        with self._lock:
            return [
                self._points[point_id]
                for point_id in sorted(self._points_by_course.get(course_id, ()))
            ]

    def find_points(self, course_id: str, name_key: str) -> Sequence[KnowledgePoint]:
        with self._lock:
            identifiers = self._point_index.get((course_id, name_key), set())
            return [self._points[identifier] for identifier in sorted(identifiers)]

    def upsert_point(self, point: KnowledgePoint) -> KnowledgePoint:
        with self._lock:
            existing = self._points.get(point.knowledge_point_id)
            if existing is not None:
                self._unindex_point(existing)
            self._points[point.knowledge_point_id] = point
            self._points_by_course[point.course_id].add(point.knowledge_point_id)
            self._index_point(point)
            return point

    def _index_point(self, point: KnowledgePoint) -> None:
        if point.status not in _INDEXED_POINT_STATUSES:
            return
        for name in (point.name, *point.aliases):
            key = norm.name_key(name)
            if key:
                self._point_index[(point.course_id, key)].add(point.knowledge_point_id)

    def _unindex_point(self, point: KnowledgePoint) -> None:
        for name in (point.name, *point.aliases):
            key = norm.name_key(name)
            if not key:
                continue
            bucket = self._point_index.get((point.course_id, key))
            if bucket is None:
                continue
            bucket.discard(point.knowledge_point_id)
            if not bucket:
                self._point_index.pop((point.course_id, key), None)

    # -- 关系 -------------------------------------------------------------
    def get_relation(self, relation_id: str) -> KnowledgeRelation | None:
        with self._lock:
            return self._relations.get(relation_id)

    def list_relations(
        self,
        course_id: str,
        *,
        statuses: Sequence[RelationStatus] | None = None,
    ) -> Sequence[KnowledgeRelation]:
        with self._lock:
            allowed = set(statuses) if statuses is not None else None
            relations = [
                self._relations[relation_id]
                for relation_id in self._relations_by_course.get(course_id, ())
                if allowed is None or self._relations[relation_id].status in allowed
            ]
        relations.sort(key=lambda item: item.relation_id)
        return relations

    def upsert_relation(self, relation: KnowledgeRelation) -> KnowledgeRelation:
        with self._lock:
            existing = self._relations.get(relation.relation_id)
            if existing is not None:
                self._out_edges[existing.source_knowledge_point_id].discard(
                    existing.relation_id
                )
                self._in_edges[existing.target_knowledge_point_id].discard(
                    existing.relation_id
                )
            self._relations[relation.relation_id] = relation
            self._relations_by_course[relation.course_id].add(relation.relation_id)
            self._out_edges[relation.source_knowledge_point_id].add(relation.relation_id)
            self._in_edges[relation.target_knowledge_point_id].add(relation.relation_id)
            return relation

    def remove_relation(self, relation_id: str) -> bool:
        with self._lock:
            existing = self._relations.pop(relation_id, None)
            if existing is None:
                return False
            self._relations_by_course[existing.course_id].discard(relation_id)
            self._out_edges[existing.source_knowledge_point_id].discard(relation_id)
            self._in_edges[existing.target_knowledge_point_id].discard(relation_id)
            return True

    def neighbors(
        self,
        knowledge_point_id: str,
        *,
        direction: NeighborDirection = "both",
        relation_types: Sequence[RelationType] | None = None,
        statuses: Sequence[RelationStatus] | None = None,
    ) -> Sequence[KnowledgeRelation]:
        with self._lock:
            identifiers: set[str] = set()
            if direction in ("out", "both"):
                identifiers |= self._out_edges.get(knowledge_point_id, set())
            if direction in ("in", "both"):
                identifiers |= self._in_edges.get(knowledge_point_id, set())
            allowed_types = set(relation_types) if relation_types is not None else None
            allowed_statuses = set(statuses) if statuses is not None else None
            relations = [
                self._relations[identifier]
                for identifier in identifiers
                if (allowed_types is None or self._relations[identifier].relation_type in allowed_types)
                and (allowed_statuses is None or self._relations[identifier].status in allowed_statuses)
            ]
        relations.sort(key=lambda item: item.relation_id)
        return relations

    # -- 修订 -------------------------------------------------------------
    def append_revision(self, revision: GraphRevision) -> GraphRevision:
        with self._lock:
            self._revisions[revision.course_id].append(revision)
            if revision.idempotency_key:
                self._idempotency[(revision.course_id, revision.idempotency_key)] = revision
            return revision

    def list_revisions(self, course_id: str) -> Sequence[GraphRevision]:
        with self._lock:
            return tuple(self._revisions.get(course_id, ()))

    def find_revision_by_idempotency_key(
        self, course_id: str, idempotency_key: str
    ) -> GraphRevision | None:
        with self._lock:
            return self._idempotency.get((course_id, idempotency_key))

    # -- 测试辅助 ---------------------------------------------------------
    def point_count(self, course_id: str) -> int:
        with self._lock:
            return len(self._points_by_course.get(course_id, ()))

    def relation_count(self, course_id: str) -> int:
        with self._lock:
            return len(self._relations_by_course.get(course_id, ()))
