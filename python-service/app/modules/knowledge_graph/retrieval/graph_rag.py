"""GraphRAG 证据检索：种子定位、受限扩展、路径与来源。

检索只做两件事：在课程图谱里定位种子知识点，然后沿关系做有预算的扩展，并返回
节点、边、路径和来源。向量检索由 A 的公开服务负责，这里只透传其结果，不复制
检索实现，也不自行拼装原文引用。
"""

from __future__ import annotations

from collections import deque
from collections.abc import Sequence

from app.contracts.resources import RetrievalEvidence
from app.modules.knowledge_graph.entities import ids
from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.errors import GraphNotFoundError
from app.modules.knowledge_graph.query.graph_query import GraphQuery
from app.modules.knowledge_graph.relations.semantics import relation_priority
from app.modules.knowledge_graph.schemas import (
    GraphEvidence,
    GraphPath,
    KnowledgePoint,
    KnowledgePointMatch,
    KnowledgePointMatchResult,
    KnowledgePointStatus,
    KnowledgeRelation,
    NodeRelevance,
    RelationStatus,
    RelationType,
)
from app.modules.knowledge_graph.settings import KnowledgeGraphSettings
from app.modules.knowledge_graph.storage.base import GraphStore

_VISIBLE_POINT_STATUSES: tuple[KnowledgePointStatus, ...] = (
    KnowledgePointStatus.CONFIRMED,
    KnowledgePointStatus.PENDING_CONFIRMATION,
)


def _point_statuses(include_pending: bool) -> tuple[KnowledgePointStatus, ...]:
    if include_pending:
        return _VISIBLE_POINT_STATUSES
    return (KnowledgePointStatus.CONFIRMED,)


def _relation_statuses(include_pending: bool) -> tuple[RelationStatus, ...]:
    if include_pending:
        return (RelationStatus.CONFIRMED, RelationStatus.PENDING_CONFIRMATION)
    return (RelationStatus.CONFIRMED,)


def score_point_match(question: str, point: KnowledgePoint) -> tuple[float, str]:
    """给知识点打分并说明匹配依据：名称/别名包含优先，其次相似度，最后定义。"""
    question_key = norm.name_key(question)
    for index, name in enumerate((point.name, *point.aliases)):
        key = norm.name_key(name)
        if key and key in question_key:
            return 1.0, "NAME" if index == 0 else "ALIAS"

    best_score = 0.0
    best_field = "NAME"
    for index, name in enumerate((point.name, *point.aliases)):
        similarity = norm.dice_similarity(question, name)
        score = round(0.9 * similarity, 4)
        if score > best_score:
            best_score = score
            best_field = "NAME" if index == 0 else "ALIAS"
    if point.description:
        similarity = norm.dice_similarity(question, point.description)
        score = round(0.6 * similarity, 4)
        if score > best_score:
            best_score = score
            best_field = "DESCRIPTION"
    return best_score, best_field


class GraphRetriever:
    """基于图结构的证据检索；受控预算保证一次查询不会拉穿整张课程图。"""

    def __init__(
        self,
        store: GraphStore,
        settings: KnowledgeGraphSettings | None = None,
    ) -> None:
        self._store = store
        self._settings = settings or KnowledgeGraphSettings()
        self._query = GraphQuery(store, self._settings)

    def match_knowledge_points(
        self,
        course_id: str,
        query: str,
        *,
        limit: int = 3,
        include_pending: bool = False,
    ) -> KnowledgePointMatchResult:
        """供 C 做知识点匹配：按名称、别名、定义打分并返回带状态的节点。"""
        allowed = _point_statuses(include_pending)
        scored: list[tuple[float, str, KnowledgePoint]] = []
        for point in self._store.list_points(course_id):
            if point.status not in allowed:
                continue
            score, matched_on = score_point_match(query, point)
            if score < self._settings.evidence_min_seed_score:
                continue
            scored.append((score, matched_on, point))
        scored.sort(key=lambda item: (-item[0], item[2].knowledge_point_id))
        matches = tuple(
            KnowledgePointMatch(
                query=query,
                knowledge_point=point,
                score=min(1.0, round(score, 4)),
                matched_on=matched_on,
            )
            for score, matched_on, point in scored[: max(1, limit)]
        )
        return KnowledgePointMatchResult(
            course_id=course_id,
            query=query,
            matches=matches,
            graph_version=self._store.current_version(course_id),
        )

    def find_evidence(
        self,
        course_id: str,
        question: str,
        *,
        seed_ids: Sequence[str] | None = None,
        max_depth: int | None = None,
        relation_types: Sequence[RelationType] | None = None,
        include_pending: bool = False,
        retrieval_evidences: Sequence[RetrievalEvidence] = (),
    ) -> GraphEvidence:
        """返回可解释的图谱证据；没有种子时明确返回空证据和告警。"""
        graph_version = self._store.current_version(course_id)
        evidence_identifier = ids.evidence_id(course_id, question, graph_version)
        warnings: list[str] = []

        seeds = self._select_seeds(
            course_id, question, seed_ids=seed_ids, include_pending=include_pending
        )
        if not seeds:
            warnings.append("no knowledge point matched the question")
            return GraphEvidence(
                evidence_id=evidence_identifier,
                course_id=course_id,
                query=question,
                graph_version=graph_version,
                retrieval_evidences=tuple(retrieval_evidences),
                truncated=False,
                warnings=tuple(warnings),
            )

        depth = (
            self._settings.expansion_max_depth if max_depth is None else max(0, max_depth)
        )
        point_statuses = _point_statuses(include_pending)
        relation_statuses = _relation_statuses(include_pending)
        nodes: dict[str, KnowledgePoint] = {
            point.knowledge_point_id: point for _, point in seeds
        }
        relations: dict[str, KnowledgeRelation] = {}
        parents: dict[str, tuple[str, KnowledgeRelation]] = {}
        depth_of: dict[str, int] = {
            point.knowledge_point_id: 0 for _, point in seeds
        }
        seed_of: dict[str, str] = {
            point.knowledge_point_id: point.knowledge_point_id for _, point in seeds
        }
        truncated = False

        queue: deque[str] = deque(point.knowledge_point_id for _, point in seeds)
        while queue:
            current = queue.popleft()
            current_depth = depth_of[current]
            if current_depth >= depth:
                continue
            neighbours = sorted(
                self._store.neighbors(
                    current,
                    direction="both",
                    relation_types=relation_types,
                    statuses=relation_statuses,
                ),
                key=lambda relation: (
                    relation_priority(relation.relation_type),
                    relation.relation_id,
                ),
            )
            for relation in neighbours:
                other_id = (
                    relation.target_knowledge_point_id
                    if relation.source_knowledge_point_id == current
                    else relation.source_knowledge_point_id
                )
                other = self._store.get_point(other_id)
                if other is None or other.status not in point_statuses:
                    continue
                relations[relation.relation_id] = relation
                if other_id in nodes:
                    continue
                if len(nodes) >= self._settings.expansion_max_nodes:
                    truncated = True
                    continue
                if len(relations) >= self._settings.expansion_max_edges:
                    truncated = True
                    continue
                nodes[other_id] = other
                parents[other_id] = (current, relation)
                depth_of[other_id] = current_depth + 1
                seed_of[other_id] = seed_of[current]
                queue.append(other_id)

        if truncated:
            warnings.append(
                f"evidence truncated at {self._settings.expansion_max_nodes} nodes"
                f" / {self._settings.expansion_max_edges} edges"
            )

        seed_scores = {point.knowledge_point_id: score for score, point in seeds}
        paths: list[GraphPath] = []
        relevances: list[NodeRelevance] = []
        for node_id in sorted(depth_of, key=lambda item: (depth_of[item], item)):
            seed_id = seed_of[node_id]
            hops = depth_of[node_id]
            if hops == 0:
                seed_point = nodes[node_id]
                relevances.append(
                    NodeRelevance(
                        knowledge_point_id=node_id,
                        seed_knowledge_point_id=node_id,
                        relation_hops=0,
                        score=min(1.0, round(seed_scores[node_id], 4)),
                        reason=f"种子知识点：{seed_point.name}",
                    )
                )
                continue
            traversal: list[tuple[str, KnowledgeRelation]] = []
            cursor = node_id
            while cursor in parents:
                parent, relation = parents[cursor]
                traversal.append((cursor, relation))
                cursor = parent
            traversal.reverse()
            node_ids = [seed_id, *(item[0] for item in traversal)]
            paths.append(
                GraphPath(
                    start_knowledge_point_id=seed_id,
                    end_knowledge_point_id=node_id,
                    knowledge_point_ids=tuple(node_ids),
                    relation_ids=tuple(item[1].relation_id for item in traversal),
                    relation_types=tuple(item[1].relation_type for item in traversal),
                )
            )
            type_chain = "→".join(item[1].relation_type.value for item in traversal)
            edge_confidences = [
                edge.confidence if edge.confidence is not None else 0.5
                for _, edge in traversal
            ]
            # 种子分数按跳数衰减，再乘路径平均置信度系数（0.8~1.0）。
            confidence_factor = 0.8 + 0.2 * (
                sum(edge_confidences) / len(edge_confidences)
            )
            score = seed_scores[seed_id] / (1 + hops) * confidence_factor
            relevances.append(
                NodeRelevance(
                    knowledge_point_id=node_id,
                    seed_knowledge_point_id=seed_id,
                    relation_hops=hops,
                    relation_types=tuple(item[1].relation_type for item in traversal),
                    score=min(1.0, round(score, 4)),
                    reason=f"与种子相距 {hops} 跳：{type_chain}",
                )
            )

        return GraphEvidence(
            evidence_id=evidence_identifier,
            course_id=course_id,
            query=question,
            graph_version=graph_version,
            seed_knowledge_point_ids=tuple(sorted(seed_scores)),
            nodes=tuple(sorted(nodes.values(), key=lambda item: item.knowledge_point_id)),
            relations=tuple(
                sorted(relations.values(), key=lambda item: item.relation_id)
            ),
            paths=tuple(paths),
            relevances=tuple(relevances),
            retrieval_evidences=tuple(retrieval_evidences),
            truncated=truncated,
            warnings=tuple(warnings),
        )

    def _select_seeds(
        self,
        course_id: str,
        question: str,
        *,
        seed_ids: Sequence[str] | None,
        include_pending: bool,
    ) -> list[tuple[float, KnowledgePoint]]:
        if seed_ids:
            allowed = _point_statuses(include_pending)
            selected: list[tuple[float, KnowledgePoint]] = []
            for seed_id in dict.fromkeys(seed_ids):
                point = self._store.get_point(seed_id)
                if point is None or point.course_id != course_id:
                    raise GraphNotFoundError("knowledgePoint", seed_id)
                if point.status not in allowed:
                    continue
                selected.append((1.0, point))
            return selected

        allowed = _point_statuses(include_pending)
        scored: list[tuple[float, KnowledgePoint]] = []
        for point in self._store.list_points(course_id):
            if point.status not in allowed:
                continue
            score, _ = score_point_match(question, point)
            if score >= self._settings.evidence_min_seed_score:
                scored.append((score, point))
        scored.sort(key=lambda item: (-item[0], item[1].knowledge_point_id))
        return scored[: self._settings.evidence_max_seeds]
