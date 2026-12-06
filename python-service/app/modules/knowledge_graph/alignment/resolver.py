"""按相似度聚类候选，输出规范知识点、合并理由与被阻断的对齐。

对齐结果回答两个问题：哪些候选可以被合并成同一个知识点，以及哪些“看起来像”
但没有合并、原因是什么。达到合并阈值的簇直接产出规范候选；介于下限和阈值之间
的成对候选进入待人工判断清单；跨课程同名术语只记录阻断原因。
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.modules.knowledge_graph.alignment.similarity import score_pair
from app.modules.knowledge_graph.entities import ids
from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.schemas import (
    AlignmentBlocked,
    AlignmentMerge,
    AlignmentReason,
    AlignmentReport,
    PointCandidate,
)
from app.modules.knowledge_graph.settings import KnowledgeGraphSettings

_MAX_BLOCKED: int = 50


def candidate_id(candidate: PointCandidate) -> str:
    """候选的确定性 ID：由课程与规范名派生，与构建后写入的知识点 ID 一致。"""
    return ids.knowledge_point_id(candidate.course_id, norm.name_key(candidate.name))


def _source_key(reference) -> tuple[str, str]:
    return (reference.chunk_id, str(reference.resource_version))


def _merge_sources(
    left: Sequence, right: Sequence
) -> tuple:
    merged = list(left)
    keys = {_source_key(reference) for reference in left}
    for reference in right:
        if _source_key(reference) not in keys:
            merged.append(reference)
            keys.add(_source_key(reference))
    return tuple(merged)


def merge_candidates(
    canonical: PointCandidate, members: Sequence[PointCandidate]
) -> PointCandidate:
    """把一簇候选合并成规范候选：保留全部别名、来源与最完整的定义。"""
    aliases: list[str] = list(canonical.aliases)
    descriptions: list[str] = [canonical.description] if canonical.description else []
    sources = list(canonical.source_references)
    section_path = canonical.section_path
    chapter_id = canonical.chapter_id
    confidence = canonical.confidence

    for member in members:
        if member is canonical:
            continue
        for alias in (member.name, *member.aliases):
            if norm.name_key(alias) == norm.name_key(canonical.name):
                continue
            if all(norm.name_key(alias) != norm.name_key(existing) for existing in aliases):
                aliases.append(alias)
        if member.description:
            descriptions.append(member.description)
        sources = list(_merge_sources(sources, member.source_references))
        if len(member.section_path) > len(section_path):
            section_path = member.section_path
        if chapter_id is None:
            chapter_id = member.chapter_id
        confidence = max(confidence, member.confidence)

    return canonical.model_copy(
        update={
            "aliases": tuple(aliases),
            "description": max(descriptions, key=len) if descriptions else None,
            "source_references": tuple(sources),
            "section_path": section_path,
            "chapter_id": chapter_id,
            "confidence": confidence,
        }
    )


@dataclass(frozen=True, slots=True)
class CandidateCluster:
    """一个规范候选及其被吸收的成员。"""

    canonical: PointCandidate
    canonical_member: PointCandidate
    members: tuple[PointCandidate, ...]
    similarity: float
    reasons: tuple[AlignmentReason, ...]

    @property
    def canonical_id(self) -> str:
        return candidate_id(self.canonical)


def _dedupe(candidates: Sequence[PointCandidate]) -> list[PointCandidate]:
    """先按（课程, 规范名键）去重，避免同一名称产生自比较。"""
    grouped: dict[tuple[str, str], PointCandidate] = {}
    for candidate in candidates:
        key = (candidate.course_id, norm.name_key(candidate.name))
        existing = grouped.get(key)
        if existing is None:
            grouped[key] = candidate
            continue
        winner = (
            existing
            if (existing.confidence, len(existing.source_references))
            >= (candidate.confidence, len(candidate.source_references))
            else candidate
        )
        grouped[key] = merge_candidates(winner, (existing, candidate))
    return sorted(grouped.values(), key=lambda item: (item.course_id, item.name))


def _pick_canonical(members: Sequence[PointCandidate]) -> PointCandidate:
    """规范名的选择顺序：置信度高、来源多、名称更长、字面稳定。"""
    return sorted(
        members,
        key=lambda item: (
            -item.confidence,
            -len(item.source_references),
            -len(item.name),
            norm.name_key(item.name),
        ),
    )[0]


def _cluster_similarity(
    canonical: PointCandidate, members: Sequence[PointCandidate]
) -> tuple[float, tuple[AlignmentReason, ...]]:
    if len(members) <= 1:
        return 1.0, ()
    scores = [score_pair(canonical, member) for member in members if member is not canonical]
    if not scores:
        return 1.0, ()
    weakest = min(score.similarity for score in scores)
    reasons: list[AlignmentReason] = []
    for score in scores:
        reasons.extend(reason for reason in score.reasons if reason not in reasons)
    return weakest, tuple(reasons)


class CandidateAligner:
    """确定性实体对齐：相同输入得到相同的簇、规范名与合并理由。"""

    def __init__(self, settings: KnowledgeGraphSettings | None = None) -> None:
        self._settings = settings or KnowledgeGraphSettings()

    def cluster(self, candidates: Sequence[PointCandidate]) -> list[CandidateCluster]:
        unique = _dedupe(candidates)
        parent = {index: index for index in range(len(unique))}

        def find(index: int) -> int:
            while parent[index] != index:
                parent[index] = parent[parent[index]]
                index = parent[index]
            return index

        def union(left: int, right: int) -> None:
            root_left, root_right = find(left), find(right)
            if root_left != root_right:
                parent[max(root_left, root_right)] = min(root_left, root_right)

        threshold = self._settings.alignment_merge_threshold
        for left in range(len(unique)):
            for right in range(left + 1, len(unique)):
                score = score_pair(unique[left], unique[right])
                if score.cross_course:
                    continue
                if score.similarity >= threshold:
                    union(left, right)

        buckets: dict[int, list[PointCandidate]] = {}
        for index, candidate in enumerate(unique):
            buckets.setdefault(find(index), []).append(candidate)

        clusters: list[CandidateCluster] = []
        for members in buckets.values():
            ordered = tuple(members)
            chosen = _pick_canonical(ordered)
            similarity, reasons = _cluster_similarity(chosen, ordered)
            clusters.append(
                CandidateCluster(
                    canonical=merge_candidates(chosen, ordered),
                    canonical_member=chosen,
                    members=ordered,
                    similarity=similarity,
                    reasons=reasons,
                )
            )
        clusters.sort(key=lambda cluster: (cluster.canonical.course_id, cluster.canonical.name))
        return clusters

    def align(self, candidates: Sequence[PointCandidate]) -> AlignmentReport:
        clusters = self.cluster(candidates)
        merges: list[AlignmentMerge] = []
        for cluster in clusters:
            absorbed = tuple(
                candidate
                for candidate in cluster.members
                if candidate is not cluster.canonical_member
            )
            if not absorbed:
                continue
            merges.append(
                AlignmentMerge(
                    canonical_point_id=cluster.canonical_id,
                    canonical_name=cluster.canonical.name,
                    merged_point_ids=tuple(candidate_id(item) for item in absorbed),
                    merged_names=tuple(item.name for item in absorbed),
                    similarity=cluster.similarity,
                    reasons=cluster.reasons,
                )
            )

        blocked = self._blocked(candidates)
        return AlignmentReport(
            merges=tuple(merges),
            blocked=blocked,
            alias_conflicts=self._alias_conflicts(clusters),
        )

    def _blocked(self, candidates: Sequence[PointCandidate]) -> tuple[AlignmentBlocked, ...]:
        unique = _dedupe(candidates)
        floor = self._settings.alignment_candidate_floor
        threshold = self._settings.alignment_merge_threshold
        blocked: list[AlignmentBlocked] = []
        for left in range(len(unique)):
            for right in range(left + 1, len(unique)):
                first, second = unique[left], unique[right]
                score = score_pair(first, second)
                if score.cross_course:
                    if norm.name_key(first.name) == norm.name_key(second.name):
                        blocked.append(
                            AlignmentBlocked(
                                left_name=first.name,
                                right_name=second.name,
                                similarity=1.0,
                                reason="CROSS_COURSE",
                                detail="同名术语分属不同课程，不合并，需负责人确认跨课程语义",
                            )
                        )
                    continue
                if floor <= score.similarity < threshold:
                    blocked.append(
                        AlignmentBlocked(
                            left_name=first.name,
                            right_name=second.name,
                            similarity=score.similarity,
                            reason="BELOW_THRESHOLD",
                            detail="相似但未达合并阈值，进入待人工判断清单",
                        )
                    )
                if len(blocked) >= _MAX_BLOCKED:
                    return tuple(blocked)
        return tuple(blocked)

    @staticmethod
    def _alias_conflicts(clusters: Sequence[CandidateCluster]) -> tuple[str, ...]:
        owners: dict[str, set[str]] = {}
        for cluster in clusters:
            names = {cluster.canonical.name, *cluster.canonical.aliases}
            for name in names:
                key = norm.name_key(name)
                if key:
                    owners.setdefault(key, set()).add(cluster.canonical.name)
        return tuple(
            sorted(f"{key} 同时属于: {', '.join(sorted(names))}")
            for key, names in owners.items()
            if len(names) > 1
        )
