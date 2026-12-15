"""图谱构建工作流：抽取 → 对齐 → 分配 ID 与状态 → 写入 → 推进版本。

构建是幂等的：知识点 ID 由课程与规范名派生，重建时先按名称/别名索引命中已有
节点，再按确定性 ID 兜底，因此同一批输入重复构建不会产生无控制的重复节点。
抽取结果默认写入 `PENDING_CONFIRMATION`，只有显式开启自动确认并同时满足阈值与
来源要求时才会写为 `CONFIRMED`。
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol, runtime_checkable

from pydantic import ValidationError

from app.contracts.resources import DocumentChunk
from app.modules.knowledge_graph.alignment.resolver import (
    CandidateAligner,
    CandidateCluster,
    candidate_id,
)
from app.modules.knowledge_graph.clock import Clock, utc_now
from app.modules.knowledge_graph.entities import ids
from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.errors import GraphValidationError
from app.modules.knowledge_graph.extraction.pipeline import RuleBasedExtractor
from app.modules.knowledge_graph.relations.semantics import canonical_edge, validate_edge
from app.modules.knowledge_graph.schemas import (
    ExtractionResult,
    GraphBuildResult,
    KnowledgePoint,
    KnowledgePointStatus,
    KnowledgeRelation,
    RelationCandidate,
    RelationStatus,
    RelationType,
)
from app.modules.knowledge_graph.settings import KnowledgeGraphSettings
from app.modules.knowledge_graph.storage.base import GraphStore

_ACTIVE_POINT_STATUSES: tuple[KnowledgePointStatus, ...] = (
    KnowledgePointStatus.CONFIRMED,
    KnowledgePointStatus.PENDING_CONFIRMATION,
)


@runtime_checkable
class KnowledgeExtractor(Protocol):
    """抽取器端口：返回候选，不写库。"""

    name: str
    version: str

    def extract(self, chunks: Sequence[DocumentChunk]) -> ExtractionResult:
        ...


class GraphBuilder:
    """把文档块候选构建为课程知识图谱。"""

    def __init__(
        self,
        store: GraphStore,
        *,
        settings: KnowledgeGraphSettings | None = None,
        extractor: KnowledgeExtractor | None = None,
        aligner: CandidateAligner | None = None,
        clock: Clock | None = None,
    ) -> None:
        self._store = store
        self._settings = settings or KnowledgeGraphSettings()
        self._extractor = extractor or RuleBasedExtractor()
        self._aligner = aligner or CandidateAligner(self._settings)
        self._clock = clock or utc_now
        self._replays: dict[tuple[str, str], GraphBuildResult] = {}

    def build(
        self,
        chunks: Sequence[DocumentChunk],
        *,
        idempotency_key: str | None = None,
    ) -> GraphBuildResult:
        """抽取并写入候选；重复提交同一幂等键时返回首次结果。"""
        if not chunks:
            raise GraphValidationError("at least one document chunk is required")
        if len(chunks) > self._settings.max_chunks_per_build:
            raise GraphValidationError(
                f"too many chunks for a single build: {len(chunks)}"
            )
        course_ids = {chunk.course_id for chunk in chunks}
        if len(course_ids) != 1:
            raise GraphValidationError("document chunks must belong to a single course")
        course_id = next(iter(course_ids))

        if idempotency_key:
            replay = self._replays.get((course_id, idempotency_key))
            if replay is not None:
                return replay.model_copy(update={"idempotent_replay": True})

        started = self._clock()
        extraction = self._extractor.extract(chunks)
        warnings: list[str] = list(extraction.warnings)
        if not extraction.points:
            result = GraphBuildResult(
                course_id=course_id,
                graph_version=self._store.current_version(course_id),
                chunks_processed=extraction.chunks_processed,
                point_count=0,
                relation_count=0,
                pending_point_count=0,
                pending_relation_count=0,
                merged_point_count=0,
                warnings=tuple([*warnings, "no knowledge point candidate extracted"]),
                duration_ms=_elapsed_ms(started, self._clock()),
            )
            if idempotency_key:
                self._replays[(course_id, idempotency_key)] = result
            return result

        clusters = self._aligner.cluster(extraction.points)
        alignment = self._aligner.align(extraction.points)
        warnings.extend(alignment.alias_conflicts)
        version = self._store.bump_version(course_id)
        now = self._clock()

        point_index: dict[str, str] = {}
        points_written: list[KnowledgePoint] = []
        for cluster in clusters:
            point = self._materialize_point(cluster, version, now, warnings)
            points_written.append(point)
            self._index_point(point_index, cluster, point, warnings)

        self._materialize_relations(
            extraction.relations, course_id, version, now, point_index, warnings
        )

        pending_points = sum(
            1 for point in points_written if point.status is KnowledgePointStatus.PENDING_CONFIRMATION
        )
        relations = self._store.list_relations(course_id)
        current_relations = [
            relation for relation in relations if relation.graph_version == version
        ]
        pending_relations = sum(
            1
            for relation in current_relations
            if relation.status is RelationStatus.PENDING_CONFIRMATION
        )

        result = GraphBuildResult(
            course_id=course_id,
            graph_version=version,
            chunks_processed=extraction.chunks_processed,
            point_count=len(points_written),
            relation_count=len(current_relations),
            pending_point_count=pending_points,
            pending_relation_count=pending_relations,
            merged_point_count=sum(len(merge.merged_point_ids) for merge in alignment.merges),
            alignment_merges=alignment.merges,
            warnings=tuple(dict.fromkeys(warnings)),
            duration_ms=_elapsed_ms(started, self._clock()),
        )
        if idempotency_key:
            self._replays[(course_id, idempotency_key)] = result
        return result

    # -- 节点 -------------------------------------------------------------
    def _materialize_point(
        self,
        cluster: CandidateCluster,
        graph_version: str,
        now: datetime,
        warnings: list[str],
    ) -> KnowledgePoint:
        candidate = cluster.canonical
        existing = self._find_existing(candidate)
        if existing is None:
            # 同名节点可能已被教师合并或废弃：保留教师决定，不重建、不复活。
            frozen = self._store.get_point(cluster.canonical_id)
            if frozen is not None:
                warnings.append(
                    f"knowledge point kept {frozen.status.value}: {frozen.name}"
                )
                return frozen
        status, status_warnings = self._decide_point_status(
            confidence=candidate.confidence,
            has_sources=bool(candidate.source_references),
            existing=existing,
        )
        warnings.extend(status_warnings)

        point_id = (
            existing.knowledge_point_id if existing is not None else cluster.canonical_id
        )
        aliases = list(existing.aliases) if existing else []
        if existing is not None and norm.name_key(existing.name) != norm.name_key(
            candidate.name
        ):
            # 改名的新写法进入别名，保证后续构建仍能命中同一个知识点。
            aliases.append(candidate.name)
        for alias in candidate.aliases:
            if norm.name_key(alias) != norm.name_key(candidate.name) and all(
                norm.name_key(alias) != norm.name_key(item) for item in aliases
            ):
                aliases.append(alias)
        descriptions = [
            item
            for item in (
                candidate.description,
                existing.description if existing else None,
            )
            if item
        ]
        source_references = list(candidate.source_references)
        if existing is not None:
            keys = {
                (reference.chunk_id, str(reference.resource_version))
                for reference in source_references
            }
            for reference in existing.source_references:
                if (reference.chunk_id, str(reference.resource_version)) not in keys:
                    source_references.append(reference)

        point = KnowledgePoint(
            knowledge_point_id=point_id,
            course_id=candidate.course_id,
            name=candidate.name if existing is None else existing.name,
            aliases=tuple(aliases),
            description=max(descriptions, key=len) if descriptions else None,
            chapter_id=candidate.chapter_id or (existing.chapter_id if existing else None),
            section_path=(
                candidate.section_path
                if candidate.section_path
                else (existing.section_path if existing else ())
            ),
            weight=existing.weight if existing else None,
            confidence=max(
                candidate.confidence,
                (existing.confidence or 0.0) if existing is not None else 0.0,
            ),
            status=status,
            source_references=tuple(source_references),
            graph_version=graph_version,
            created_at=existing.created_at if existing else now,
            updated_at=now,
            extraction=candidate.extraction,
            merged_into=existing.merged_into if existing else None,
        )
        return self._store.upsert_point(point)

    def _find_existing(self, candidate) -> KnowledgePoint | None:
        """先按名称/别名命中已有关联节点，再按确定性 ID 兜底。"""
        names = (candidate.name, *candidate.aliases)
        matches: list[KnowledgePoint] = []
        seen: set[str] = set()
        for name in names:
            key = norm.name_key(name)
            if not key:
                continue
            for point in self._store.find_points(candidate.course_id, key):
                if point.knowledge_point_id in seen:
                    continue
                if point.status not in _ACTIVE_POINT_STATUSES:
                    continue
                seen.add(point.knowledge_point_id)
                matches.append(point)
        if matches:
            matches.sort(
                key=lambda point: (
                    point.status is not KnowledgePointStatus.CONFIRMED,
                    -point.updated_at.timestamp(),
                    point.knowledge_point_id,
                )
            )
            return matches[0]
        fallback = self._store.get_point(candidate_id(candidate))
        if fallback is not None and fallback.status in _ACTIVE_POINT_STATUSES:
            return fallback
        return None

    def _index_point(
        self,
        index: dict[str, str],
        cluster: CandidateCluster,
        point: KnowledgePoint,
        warnings: list[str],
    ) -> None:
        names = {point.name, *point.aliases}
        for member in cluster.members:
            names.add(member.name)
            names.update(member.aliases)
        for name in names:
            key = norm.name_key(name)
            if not key:
                continue
            existing = index.get(key)
            if existing is not None and existing != point.knowledge_point_id:
                warnings.append(f"alias collision resolved by first writer: {name}")
                continue
            index[key] = point.knowledge_point_id

    def _decide_point_status(
        self,
        *,
        confidence: float,
        has_sources: bool,
        existing: KnowledgePoint | None,
    ) -> tuple[KnowledgePointStatus, list[str]]:
        if existing is not None:
            if existing.status is KnowledgePointStatus.DISABLED:
                return KnowledgePointStatus.DISABLED, [
                    f"disabled knowledge point kept disabled: {existing.name}"
                ]
            if existing.status is KnowledgePointStatus.CONFIRMED:
                return KnowledgePointStatus.CONFIRMED, []
        if not has_sources:
            return KnowledgePointStatus.PENDING_CONFIRMATION, [
                "candidate without source references stays pending confirmation"
            ]
        if (
            self._settings.allow_auto_confirm
            and confidence >= self._settings.auto_confirm_confidence
            and confidence >= self._settings.min_point_confidence
        ):
            return KnowledgePointStatus.CONFIRMED, []
        return KnowledgePointStatus.PENDING_CONFIRMATION, []

    # -- 关系 -------------------------------------------------------------
    def _resolve_endpoint(
        self, course_id: str, name: str, index: dict[str, str]
    ) -> str | None:
        key = norm.name_key(name)
        if key in index:
            return index[key]
        matches = [
            point
            for point in self._store.find_points(course_id, key)
            if point.status in _ACTIVE_POINT_STATUSES
        ]
        return matches[0].knowledge_point_id if matches else None

    def _materialize_relations(
        self,
        candidates: Sequence[RelationCandidate],
        course_id: str,
        graph_version: str,
        now: datetime,
        index: dict[str, str],
        warnings: list[str],
    ) -> None:
        for candidate in candidates:
            source_id = self._resolve_endpoint(course_id, candidate.source_name, index)
            target_id = self._resolve_endpoint(course_id, candidate.target_name, index)
            if source_id is None or target_id is None:
                warnings.append(
                    f"relation endpoint unresolved: {candidate.source_name}"
                    f" -> {candidate.target_name}"
                )
                continue

            relation_type, canonical_source, canonical_target = canonical_edge(
                candidate.relation_type, source_id, target_id
            )
            try:
                validate_edge(relation_type, canonical_source, canonical_target)
            except GraphValidationError as error:
                warnings.append(f"relation dropped: {error}")
                continue

            relation_identifier = ids.relation_id(
                course_id, canonical_source, relation_type.value, canonical_target
            )
            existing = self._store.get_relation(relation_identifier)
            if existing is not None and existing.status in (
                RelationStatus.CONFIRMED,
                RelationStatus.REJECTED,
            ):
                status = existing.status
            elif not candidate.source_references:
                status = RelationStatus.PENDING_CONFIRMATION
                warnings.append("relation without source references stays pending")
            elif (
                self._settings.allow_auto_confirm
                and candidate.confidence >= self._settings.auto_confirm_confidence
                and candidate.confidence >= self._settings.min_relation_confidence
            ):
                status = RelationStatus.CONFIRMED
            else:
                status = RelationStatus.PENDING_CONFIRMATION

            source_references = list(candidate.source_references)
            if existing is not None:
                keys = {
                    (reference.chunk_id, str(reference.resource_version))
                    for reference in source_references
                }
                for reference in existing.source_references:
                    if (reference.chunk_id, str(reference.resource_version)) not in keys:
                        source_references.append(reference)

            try:
                relation = KnowledgeRelation(
                    relation_id=relation_identifier,
                    course_id=course_id,
                    source_knowledge_point_id=canonical_source,
                    target_knowledge_point_id=canonical_target,
                    relation_type=relation_type,
                    confidence=max(
                        candidate.confidence,
                        (existing.confidence or 0.0) if existing is not None else 0.0,
                    ),
                    status=status,
                    source_references=tuple(source_references),
                    graph_version=graph_version,
                    created_at=existing.created_at if existing else now,
                    updated_at=now,
                    extraction=candidate.extraction,
                )
            except ValidationError as error:
                # 单条脏数据不应中断整次构建；记录原因后跳过。
                warnings.append(
                    "relation dropped by contract validation: "
                    f"{error.errors()[0]['msg']}"
                )
                continue
            self._store.upsert_relation(relation)


def _elapsed_ms(started: datetime, finished: datetime) -> int:
    return max(0, int((finished - started).total_seconds() * 1000))


__all__ = [
    "GraphBuilder",
    "KnowledgeExtractor",
    "RelationType",
]
