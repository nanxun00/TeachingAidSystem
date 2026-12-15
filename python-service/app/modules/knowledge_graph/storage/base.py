"""图谱存储端口。

模块对存储只依赖这一组操作，因此内存实现（默认，供测试与离线 PoC）与
Neo4j 实现可以互换。端口不暴露事务细节，仓储调用方只按业务语义读写。
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal, Protocol, runtime_checkable

from app.modules.knowledge_graph.schemas import (
    GraphRevision,
    KnowledgePoint,
    KnowledgeRelation,
    RelationStatus,
    RelationType,
)

type NeighborDirection = Literal["out", "in", "both"]


@runtime_checkable
class GraphStore(Protocol):
    """知识图谱存储端口。"""

    def current_version(self, course_id: str) -> str:
        """返回课程当前图谱版本；从未构建过时返回 `v0`。"""
        ...

    def bump_version(self, course_id: str) -> str:
        """分配并返回下一个图谱版本，一次构建或一次校准只分配一次。"""
        ...

    def get_point(self, knowledge_point_id: str) -> KnowledgePoint | None:
        ...

    def list_points(self, course_id: str) -> Sequence[KnowledgePoint]:
        ...

    def find_points(self, course_id: str, name_key: str) -> Sequence[KnowledgePoint]:
        """按规范名键或别名键查找知识点，用于去重和跨文档归一。"""
        ...

    def upsert_point(self, point: KnowledgePoint) -> KnowledgePoint:
        ...

    def get_relation(self, relation_id: str) -> KnowledgeRelation | None:
        ...

    def list_relations(
        self,
        course_id: str,
        *,
        statuses: Sequence[RelationStatus] | None = None,
    ) -> Sequence[KnowledgeRelation]:
        ...

    def upsert_relation(self, relation: KnowledgeRelation) -> KnowledgeRelation:
        ...

    def remove_relation(self, relation_id: str) -> bool:
        """物理删除关系，用于合并/拆分后的端点改写；状态废弃请改用 upsert。"""
        ...

    def neighbors(
        self,
        knowledge_point_id: str,
        *,
        direction: NeighborDirection = "both",
        relation_types: Sequence[RelationType] | None = None,
        statuses: Sequence[RelationStatus] | None = None,
    ) -> Sequence[KnowledgeRelation]:
        """返回与该知识点相邻的关系，`direction` 以查询点为参照。"""
        ...

    def append_revision(self, revision: GraphRevision) -> GraphRevision:
        ...

    def list_revisions(self, course_id: str) -> Sequence[GraphRevision]:
        ...

    def find_revision_by_idempotency_key(
        self, course_id: str, idempotency_key: str
    ) -> GraphRevision | None:
        ...
