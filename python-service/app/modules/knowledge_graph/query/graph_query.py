"""图谱查询：子图、邻接、先修/后继路径与导出。

可见性规则在本模块统一实现：正式查询只看 `CONFIRMED`；`include_pending=True`
时额外放行待确认数据，并在结果里显式标记，调用方不得把它当作已确认事实。
`MERGED`、`DISABLED` 节点和 `REJECTED` 关系永不参与查询与导出。
"""

from __future__ import annotations

from collections import deque
from collections.abc import Sequence

from app.modules.knowledge_graph.clock import Clock, utc_now
from app.modules.knowledge_graph.errors import GraphNotFoundError
from app.modules.knowledge_graph.relations.semantics import is_symmetric
from app.modules.knowledge_graph.schemas import (
    GraphEdge,
    GraphNode,
    GraphPath,
    GraphQueryResult,
    KnowledgeGraphView,
    KnowledgePoint,
    KnowledgePointStatus,
    KnowledgeRelation,
    PathReport,
    RelationStatus,
    RelationType,
)
from app.modules.knowledge_graph.settings import KnowledgeGraphSettings
from app.modules.knowledge_graph.storage.base import GraphStore

_ACTIVE_POINTS: tuple[KnowledgePointStatus, ...] = (
    KnowledgePointStatus.CONFIRMED,
)
_ACTIVE_RELATIONS: tuple[RelationStatus, ...] = (RelationStatus.CONFIRMED,)
_PENDING_POINTS: tuple[KnowledgePointStatus, ...] = (
    KnowledgePointStatus.PENDING_CONFIRMATION,
)
_PENDING_RELATIONS: tuple[RelationStatus, ...] = (RelationStatus.PENDING_CONFIRMATION,)


def _point_statuses(include_pending: bool) -> tuple[KnowledgePointStatus, ...]:
    if include_pending:
        return (*_ACTIVE_POINTS, *_PENDING_POINTS)
    return _ACTIVE_POINTS


def _relation_statuses(include_pending: bool) -> tuple[RelationStatus, ...]:
    if include_pending:
        return (*_ACTIVE_RELATIONS, *_PENDING_RELATIONS)
    return _ACTIVE_RELATIONS


def _as_path(
    start_id: str,
    end_id: str,
    traversal: Sequence[tuple[str, KnowledgeRelation]],
) -> GraphPath:
    node_ids = [start_id]
    relation_ids: list[str] = []
    relation_types: list[RelationType] = []
    for next_id, relation in traversal:
        node_ids.append(next_id)
        relation_ids.append(relation.relation_id)
        relation_types.append(relation.relation_type)
    return GraphPath(
        start_knowledge_point_id=start_id,
        end_knowledge_point_id=end_id,
        knowledge_point_ids=tuple(node_ids),
        relation_ids=tuple(relation_ids),
        relation_types=tuple(relation_types),
    )


class GraphQuery:
    """对存储端口做只读查询；不写库，也不改变任何状态。"""

    def __init__(
        self,
        store: GraphStore,
        settings: KnowledgeGraphSettings | None = None,
        *,
        clock: Clock | None = None,
    ) -> None:
        self._store = store
        self._settings = settings or KnowledgeGraphSettings()
        self._clock = clock or utc_now

    def get_point(self, knowledge_point_id: str) -> KnowledgePoint:
        point = self._store.get_point(knowledge_point_id)
        if point is None:
            raise GraphNotFoundError("knowledgePoint", knowledge_point_id)
        return point

    def subgraph(
        self,
        course_id: str,
        knowledge_point_ids: Sequence[str],
        *,
        depth: int | None = None,
        relation_types: Sequence[RelationType] | None = None,
        include_pending: bool = False,
        max_nodes: int | None = None,
    ) -> GraphQueryResult:
        """以给定知识点为种子做受限广度扩展。"""
        requested_depth = (
            self._settings.query_default_depth if depth is None else max(0, depth)
        )
        budget = max_nodes or self._settings.export_max_nodes
        statuses = _relation_statuses(include_pending)
        point_statuses = _point_statuses(include_pending)

        nodes: dict[str, KnowledgePoint] = {}
        relations: dict[str, KnowledgeRelation] = {}
        warnings: list[str] = []
        truncated = False

        queue: deque[tuple[str, int]] = deque()
        for seed in dict.fromkeys(knowledge_point_ids):
            point = self._store.get_point(seed)
            if point is None:
                raise GraphNotFoundError("knowledgePoint", seed)
            if point.course_id != course_id:
                raise GraphNotFoundError("knowledgePoint", seed)
            if point.status not in point_statuses:
                warnings.append(f"seed excluded by status: {seed}")
                continue
            queue.append((seed, 0))
            nodes[seed] = point

        if not knowledge_point_ids:
            warnings.append("no seed knowledge point supplied")

        while queue:
            current_id, current_depth = queue.popleft()
            if current_depth >= requested_depth:
                continue
            for relation in self._store.neighbors(
                current_id,
                direction="both",
                relation_types=relation_types,
                statuses=statuses,
            ):
                other_id = (
                    relation.target_knowledge_point_id
                    if relation.source_knowledge_point_id == current_id
                    else relation.source_knowledge_point_id
                )
                other = self._store.get_point(other_id)
                if other is None or other.status not in point_statuses:
                    continue
                relations[relation.relation_id] = relation
                if other_id in nodes:
                    continue
                if len(nodes) >= budget:
                    truncated = True
                    continue
                nodes[other_id] = other
                queue.append((other_id, current_depth + 1))

        if truncated:
            warnings.append(f"subgraph truncated at {budget} nodes")

        return GraphQueryResult(
            course_id=course_id,
            graph_version=self._store.current_version(course_id),
            requested_depth=requested_depth,
            nodes=tuple(sorted(nodes.values(), key=lambda item: item.knowledge_point_id)),
            relations=tuple(
                sorted(relations.values(), key=lambda item: item.relation_id)
            ),
            truncated=truncated,
            pending_included=include_pending,
            warnings=tuple(warnings),
        )

    def adjacency(
        self,
        knowledge_point_id: str,
        *,
        include_pending: bool = False,
    ) -> GraphQueryResult:
        """单跳邻接查询，返回中心节点及其直接邻居。"""
        point = self.get_point(knowledge_point_id)
        return self.subgraph(
            point.course_id,
            (knowledge_point_id,),
            depth=1,
            include_pending=include_pending,
        )

    def _traverse(
        self,
        knowledge_point_id: str,
        *,
        direction: str,
        max_depth: int,
        include_pending: bool,
        max_nodes: int,
    ) -> tuple[list[GraphPath], dict[str, KnowledgePoint], dict[str, KnowledgeRelation], bool]:
        statuses = _relation_statuses(include_pending)
        point_statuses = _point_statuses(include_pending)
        relation_type = RelationType.PREREQUISITE
        edge_direction = "in" if direction == "PREREQUISITE" else "out"

        visited: dict[str, KnowledgePoint] = {knowledge_point_id: self.get_point(knowledge_point_id)}
        relations: dict[str, KnowledgeRelation] = {}
        paths: list[GraphPath] = []
        parents: dict[str, tuple[str, KnowledgeRelation]] = {}
        depth_of: dict[str, int] = {knowledge_point_id: 0}
        queue: deque[str] = deque([knowledge_point_id])
        truncated = False

        while queue and max_depth > 0:
            current = queue.popleft()
            current_depth = depth_of[current]
            if current_depth >= max_depth:
                continue
            for relation in self._store.neighbors(
                current,
                direction=edge_direction,
                relation_types=(relation_type,),
                statuses=statuses,
            ):
                other_id = (
                    relation.source_knowledge_point_id
                    if edge_direction == "in"
                    else relation.target_knowledge_point_id
                )
                other = self._store.get_point(other_id)
                if other is None or other.status not in point_statuses:
                    continue
                relations[relation.relation_id] = relation
                if other_id in visited:
                    continue
                if len(visited) >= max_nodes:
                    truncated = True
                    continue
                visited[other_id] = other
                parents[other_id] = (current, relation)
                depth_of[other_id] = current_depth + 1
                queue.append(other_id)

        for node_id in sorted(depth_of, key=lambda item: (depth_of[item], item)):
            if node_id == knowledge_point_id:
                continue
            traversal: list[tuple[str, KnowledgeRelation]] = []
            cursor = node_id
            while cursor in parents:
                parent, relation = parents[cursor]
                traversal.append((cursor, relation))
                cursor = parent
            traversal.reverse()
            paths.append(_as_path(knowledge_point_id, node_id, traversal))

        return paths, visited, relations, truncated

    def prerequisites(
        self,
        knowledge_point_id: str,
        *,
        max_depth: int | None = None,
        include_pending: bool = False,
        max_nodes: int | None = None,
    ) -> PathReport:
        """查询先修链：沿 `PREREQUISITE` 的反向边回溯。"""
        return self._path_report(
            knowledge_point_id,
            direction="PREREQUISITE",
            max_depth=max_depth,
            include_pending=include_pending,
            max_nodes=max_nodes,
        )

    def successors(
        self,
        knowledge_point_id: str,
        *,
        max_depth: int | None = None,
        include_pending: bool = False,
        max_nodes: int | None = None,
    ) -> PathReport:
        """查询后继链：沿 `PREREQUISITE` 的正向边展开。"""
        return self._path_report(
            knowledge_point_id,
            direction="SUCCESSOR",
            max_depth=max_depth,
            include_pending=include_pending,
            max_nodes=max_nodes,
        )

    def _path_report(
        self,
        knowledge_point_id: str,
        *,
        direction: str,
        max_depth: int | None,
        include_pending: bool,
        max_nodes: int | None,
    ) -> PathReport:
        point = self.get_point(knowledge_point_id)
        depth = self._settings.expansion_max_depth if max_depth is None else max(0, max_depth)
        budget = max_nodes or self._settings.expansion_max_nodes
        paths, nodes, relations, truncated = self._traverse(
            knowledge_point_id,
            direction=direction,
            max_depth=depth,
            include_pending=include_pending,
            max_nodes=budget,
        )
        return PathReport(
            course_id=point.course_id,
            knowledge_point_id=knowledge_point_id,
            direction="PREREQUISITE" if direction == "PREREQUISITE" else "SUCCESSOR",
            max_depth=depth,
            paths=tuple(paths),
            nodes=tuple(sorted(nodes.values(), key=lambda item: item.knowledge_point_id)),
            relations=tuple(sorted(relations.values(), key=lambda item: item.relation_id)),
            truncated=truncated,
            graph_version=self._store.current_version(point.course_id),
        )

    def shortest_path(
        self,
        source_knowledge_point_id: str,
        target_knowledge_point_id: str,
        *,
        max_depth: int | None = None,
        relation_types: Sequence[RelationType] | None = None,
        include_pending: bool = False,
    ) -> GraphPath | None:
        """两个知识点之间的最短关系路径（按无向遍历），找不到返回 None。"""
        source = self.get_point(source_knowledge_point_id)
        target = self.get_point(target_knowledge_point_id)
        if source.course_id != target.course_id:
            raise GraphNotFoundError("knowledgePoint", target_knowledge_point_id)
        if source_knowledge_point_id == target_knowledge_point_id:
            return GraphPath(
                start_knowledge_point_id=source_knowledge_point_id,
                end_knowledge_point_id=target_knowledge_point_id,
                knowledge_point_ids=(source_knowledge_point_id,),
            )

        depth_budget = (
            self._settings.expansion_max_depth if max_depth is None else max(0, max_depth)
        )
        statuses = _relation_statuses(include_pending)
        point_statuses = _point_statuses(include_pending)
        parents: dict[str, tuple[str, KnowledgeRelation]] = {}
        visited = {source_knowledge_point_id}
        queue: deque[tuple[str, int]] = deque([(source_knowledge_point_id, 0)])

        while queue:
            current, depth = queue.popleft()
            if depth >= depth_budget:
                continue
            for relation in self._store.neighbors(
                current,
                direction="both",
                relation_types=relation_types,
                statuses=statuses,
            ):
                other_id = (
                    relation.target_knowledge_point_id
                    if relation.source_knowledge_point_id == current
                    else relation.source_knowledge_point_id
                )
                if other_id in visited:
                    continue
                other = self._store.get_point(other_id)
                if other is None or other.status not in point_statuses:
                    continue
                visited.add(other_id)
                parents[other_id] = (current, relation)
                if other_id == target_knowledge_point_id:
                    traversal: list[tuple[str, KnowledgeRelation]] = []
                    cursor = other_id
                    while cursor in parents:
                        previous, edge = parents[cursor]
                        traversal.append((cursor, edge))
                        cursor = previous
                    traversal.reverse()
                    return _as_path(
                        source_knowledge_point_id, target_knowledge_point_id, traversal
                    )
                queue.append((other_id, depth + 1))
        return None

    def export(
        self,
        course_id: str,
        *,
        include_pending: bool = True,
        chapter_id: str | None = None,
    ) -> KnowledgeGraphView:
        """导出前端可直接渲染的节点与边；`include_pending=True` 时标记待确认数据。"""
        point_statuses = _point_statuses(include_pending)
        relation_statuses = _relation_statuses(include_pending)
        warnings: list[str] = []

        points = [
            point
            for point in self._store.list_points(course_id)
            if point.status in point_statuses
            and (chapter_id is None or point.chapter_id == chapter_id)
        ]
        node_ids = {point.knowledge_point_id for point in points}
        relations = [
            relation
            for relation in self._store.list_relations(
                course_id, statuses=relation_statuses
            )
            if relation.source_knowledge_point_id in node_ids
            and relation.target_knowledge_point_id in node_ids
        ]

        budget = self._settings.export_max_nodes
        truncated = len(points) > budget
        if truncated:
            warnings.append(f"export truncated at {budget} nodes")
            points = points[:budget]
            node_ids = {point.knowledge_point_id for point in points}
            relations = [
                relation
                for relation in relations
                if relation.source_knowledge_point_id in node_ids
                and relation.target_knowledge_point_id in node_ids
            ]

        degree: dict[str, int] = {identifier: 0 for identifier in node_ids}
        pending_degree: dict[str, int] = {identifier: 0 for identifier in node_ids}
        for relation in relations:
            for identifier in (
                relation.source_knowledge_point_id,
                relation.target_knowledge_point_id,
            ):
                degree[identifier] += 1
                if relation.status is RelationStatus.PENDING_CONFIRMATION:
                    pending_degree[identifier] += 1

        nodes = tuple(
            GraphNode(
                node_id=point.knowledge_point_id,
                name=point.name,
                aliases=point.aliases,
                chapter_id=point.chapter_id,
                section_path=point.section_path,
                status=point.status,
                confidence=point.confidence,
                weight=point.weight,
                degree=degree.get(point.knowledge_point_id, 0),
                pending_relation_count=pending_degree.get(point.knowledge_point_id, 0),
                source_chunk_ids=point.source_chunk_ids,
            )
            for point in points
        )
        edges = tuple(
            GraphEdge(
                edge_id=relation.relation_id,
                source_node_id=relation.source_knowledge_point_id,
                target_node_id=relation.target_knowledge_point_id,
                relation_type=relation.relation_type,
                status=relation.status,
                confidence=relation.confidence,
                symmetric=is_symmetric(relation.relation_type),
                source_chunk_ids=relation.source_chunk_ids,
            )
            for relation in relations
        )
        return KnowledgeGraphView(
            course_id=course_id,
            graph_version=self._store.current_version(course_id),
            nodes=nodes,
            edges=edges,
            pending_node_count=sum(
                1 for node in nodes if node.status is KnowledgePointStatus.PENDING_CONFIRMATION
            ),
            pending_edge_count=sum(
                1 for edge in edges if edge.status is RelationStatus.PENDING_CONFIRMATION
            ),
            truncated=truncated,
            warnings=tuple(warnings),
            generated_at=self._clock(),
        )
