"""图谱校准工作流：修改、合并、拆分和失效，并保存变更前后快照。

教师校准的权限与审核流程由 Java 负责，本模块只执行已授权的图谱变更，并保证每次
变更都能回答三个问题：改了什么、改前是什么、改后是什么。所有变更都推进图谱
版本并写一条修订记录。

实现分两步：先整体校验（不写库），再分配版本并写入，避免校验失败留下空版本。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.modules.knowledge_graph.clock import Clock, utc_now
from app.modules.knowledge_graph.entities import ids
from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.errors import (
    GraphConflictError,
    GraphNotFoundError,
    GraphValidationError,
)
from app.modules.knowledge_graph.relations.semantics import canonical_edge, validate_edge
from app.modules.knowledge_graph.schemas import (
    CorrectionActor,
    DisablePointCommand,
    GraphCorrectionCommand,
    GraphRevision,
    KnowledgePoint,
    KnowledgePointStatus,
    KnowledgeRelation,
    MergePointsCommand,
    PointPatch,
    RelationStatus,
    RelationType,
    SetRelationStatusCommand,
    SplitPointCommand,
    SplitPointPart,
    UpdatePointCommand,
    UpsertRelationCommand,
)
from app.modules.knowledge_graph.settings import KnowledgeGraphSettings
from app.modules.knowledge_graph.storage.base import GraphStore

_ACTIVE_POINT_STATUSES: tuple[KnowledgePointStatus, ...] = (
    KnowledgePointStatus.CONFIRMED,
    KnowledgePointStatus.PENDING_CONFIRMATION,
)


@dataclass(slots=True)
class _UpdateState:
    point: KnowledgePoint
    new_name: str | None
    aliases: tuple[str, ...] | None
    patch: PointPatch


@dataclass(slots=True)
class _MergeState:
    canonical: KnowledgePoint
    absorbed: tuple[KnowledgePoint, ...]
    relations: tuple[KnowledgeRelation, ...]


@dataclass(slots=True)
class _SplitState:
    origin: KnowledgePoint
    parts: tuple[SplitPointPart, ...]
    moved: dict[str, KnowledgeRelation]


@dataclass(slots=True)
class _DisableState:
    point: KnowledgePoint
    relations: tuple[KnowledgeRelation, ...]


@dataclass(slots=True)
class _RelationState:
    relation: KnowledgeRelation | None
    relation_id: str
    canonical_source_id: str
    canonical_target_id: str
    relation_type: RelationType
    status: RelationStatus
    confidence: float | None


@dataclass(slots=True)
class _PlannedState:
    payload: Any
    point_ids: tuple[str, ...]
    relation_ids: tuple[str, ...]


def _dump_point(point: KnowledgePoint) -> dict[str, Any]:
    return point.model_dump(mode="json")


def _dump_relation(relation: KnowledgeRelation) -> dict[str, Any]:
    return relation.model_dump(mode="json")


def _source_key(reference) -> tuple[str, str]:
    return (reference.chunk_id, str(reference.resource_version))


def _union_sources(first, second):
    merged = list(first)
    keys = {_source_key(reference) for reference in merged}
    for reference in second:
        if _source_key(reference) not in keys:
            merged.append(reference)
            keys.add(_source_key(reference))
    return tuple(merged)


class GraphCorrections:
    """执行教师校准命令并记录修订。"""

    def __init__(
        self,
        store: GraphStore,
        *,
        settings: KnowledgeGraphSettings | None = None,
        clock: Clock | None = None,
    ) -> None:
        self._store = store
        self._settings = settings or KnowledgeGraphSettings()
        self._clock = clock or utc_now

    def apply(
        self,
        command: GraphCorrectionCommand,
        *,
        actor: CorrectionActor,
        idempotency_key: str | None = None,
    ) -> GraphRevision:
        """校验、写入并返回修订记录；同一幂等键只执行一次。"""
        if idempotency_key:
            replay = self._store.find_revision_by_idempotency_key(
                command.course_id, idempotency_key
            )
            if replay is not None:
                return replay

        plan = self._plan(command)
        version_before = self._store.current_version(command.course_id)
        version_after = self._store.bump_version(command.course_id)
        now = self._clock()

        if isinstance(command, UpdatePointCommand):
            before, after = self._commit_update(plan.payload, version_after, now)
        elif isinstance(command, MergePointsCommand):
            before, after = self._commit_merge(plan.payload, version_after, now)
        elif isinstance(command, SplitPointCommand):
            before, after = self._commit_split(plan.payload, version_after, now)
        elif isinstance(command, DisablePointCommand):
            before, after = self._commit_disable(plan.payload, version_after, now)
        elif isinstance(command, UpsertRelationCommand):
            before, after = self._commit_upsert_relation(
                plan.payload, command, version_after, now
            )
        else:
            before, after = self._commit_relation_status(
                plan.payload, command, version_after, now
            )

        revision = GraphRevision(
            revision_id=ids.revision_id(command.course_id, version_after, command.kind),
            course_id=command.course_id,
            kind=command.kind,
            graph_version_before=version_before,
            graph_version_after=version_after,
            actor=actor,
            reason=command.reason,
            before=before,
            after=after,
            affected_knowledge_point_ids=plan.point_ids,
            affected_relation_ids=plan.relation_ids,
            occurred_at=now,
            idempotency_key=idempotency_key,
        )
        return self._store.append_revision(revision)

    # -- 校验阶段 ---------------------------------------------------------
    def _plan(self, command: GraphCorrectionCommand) -> _PlannedState:
        if isinstance(command, UpdatePointCommand):
            return self._plan_update(command)
        if isinstance(command, MergePointsCommand):
            return self._plan_merge(command)
        if isinstance(command, SplitPointCommand):
            return self._plan_split(command)
        if isinstance(command, DisablePointCommand):
            return self._plan_disable(command)
        if isinstance(command, UpsertRelationCommand):
            return self._plan_upsert_relation(command)
        return self._plan_relation_status(command)

    def _require_point(self, course_id: str, point_id: str) -> KnowledgePoint:
        point = self._store.get_point(point_id)
        if point is None or point.course_id != course_id:
            raise GraphNotFoundError("knowledgePoint", point_id)
        return point

    @staticmethod
    def _require_active(point: KnowledgePoint) -> None:
        if point.status not in _ACTIVE_POINT_STATUSES:
            raise GraphConflictError(
                "knowledge point is not active", {"status": point.status.value}
            )

    def _plan_update(self, command: UpdatePointCommand) -> _PlannedState:
        point = self._require_point(command.course_id, command.knowledge_point_id)
        self._require_active(point)
        patch = command.changes
        if patch.is_empty:
            raise GraphConflictError("UPDATE_POINT requires at least one change")

        new_name: str | None = None
        if patch.name is not None:
            new_name = norm.normalize_display_name(patch.name)
            if not norm.is_valid_term(new_name):
                raise GraphValidationError("knowledge point name is not a valid term")
            key = norm.name_key(new_name)
            if key != norm.name_key(point.name):
                duplicates = [
                    candidate
                    for candidate in self._store.find_points(command.course_id, key)
                    if candidate.knowledge_point_id != point.knowledge_point_id
                    and candidate.status in _ACTIVE_POINT_STATUSES
                ]
                if duplicates:
                    raise GraphConflictError(
                        "another active knowledge point already uses this name"
                    )

        if patch.status is not None:
            if patch.status in (
                KnowledgePointStatus.MERGED,
                KnowledgePointStatus.DISABLED,
            ):
                raise GraphConflictError(
                    "use MERGE_POINTS or DISABLE_POINT for this status change"
                )
            if (
                patch.status is KnowledgePointStatus.CONFIRMED
                and not point.source_references
            ):
                raise GraphConflictError(
                    "cannot confirm a knowledge point without source references"
                )

        aliases: tuple[str, ...] | None = None
        if patch.aliases is not None:
            target_name = new_name or point.name
            aliases = tuple(
                alias
                for alias in dict.fromkeys(patch.aliases)
                if norm.name_key(alias)
                and norm.name_key(alias) != norm.name_key(target_name)
            )

        state = _UpdateState(
            point=point, new_name=new_name, aliases=aliases, patch=patch
        )
        return _PlannedState(
            payload=state,
            point_ids=(point.knowledge_point_id,),
            relation_ids=(),
        )

    def _plan_merge(self, command: MergePointsCommand) -> _PlannedState:
        canonical = self._require_point(command.course_id, command.canonical_point_id)
        self._require_active(canonical)
        absorbed = tuple(
            self._require_point(command.course_id, identifier)
            for identifier in command.merged_point_ids
        )
        for point in absorbed:
            self._require_active(point)
        relations = tuple(
            relation
            for point in absorbed
            for relation in self._store.neighbors(point.knowledge_point_id, direction="both")
        )
        return _PlannedState(
            payload=_MergeState(
                canonical=canonical, absorbed=absorbed, relations=relations
            ),
            point_ids=(canonical.knowledge_point_id,)
            + tuple(point.knowledge_point_id for point in absorbed),
            relation_ids=tuple(sorted({relation.relation_id for relation in relations})),
        )

    def _plan_split(self, command: SplitPointCommand) -> _PlannedState:
        origin = self._require_point(command.course_id, command.knowledge_point_id)
        self._require_active(origin)

        moved: dict[str, KnowledgeRelation] = {}
        origin_key = norm.name_key(origin.name)
        for part in command.parts:
            name = norm.normalize_display_name(part.name)
            if not norm.is_valid_term(name):
                raise GraphValidationError("split part name is not a valid term")
            key = norm.name_key(name)
            if key == origin_key:
                raise GraphConflictError("split part name must differ from the origin")
            occupied = [
                candidate
                for candidate in self._store.find_points(command.course_id, key)
                if candidate.knowledge_point_id != origin.knowledge_point_id
                and candidate.status in _ACTIVE_POINT_STATUSES
            ]
            if occupied:
                raise GraphConflictError("split part name is already used in this course")
            if part.status in (
                KnowledgePointStatus.MERGED,
                KnowledgePointStatus.DISABLED,
            ):
                raise GraphConflictError("split part status must be pending or confirmed")
            if (
                part.status is KnowledgePointStatus.CONFIRMED
                and not origin.source_references
            ):
                raise GraphConflictError(
                    "cannot create a confirmed part without source references"
                )
            for relation_id in part.relation_ids:
                relation = self._store.get_relation(relation_id)
                if relation is None or relation.course_id != command.course_id:
                    raise GraphNotFoundError("knowledgeRelation", relation_id)
                if origin.knowledge_point_id not in (
                    relation.source_knowledge_point_id,
                    relation.target_knowledge_point_id,
                ):
                    raise GraphConflictError(
                        "moved relation must be attached to the origin knowledge point"
                    )
                moved[relation_id] = relation

        return _PlannedState(
            payload=_SplitState(origin=origin, parts=command.parts, moved=moved),
            point_ids=(origin.knowledge_point_id,),
            relation_ids=tuple(sorted(moved)),
        )

    def _plan_disable(self, command: DisablePointCommand) -> _PlannedState:
        point = self._require_point(command.course_id, command.knowledge_point_id)
        self._require_active(point)
        relations = (
            tuple(self._store.neighbors(point.knowledge_point_id, direction="both"))
            if command.cascade_relations
            else ()
        )
        return _PlannedState(
            payload=_DisableState(point=point, relations=relations),
            point_ids=(point.knowledge_point_id,),
            relation_ids=tuple(sorted(relation.relation_id for relation in relations)),
        )

    def _plan_upsert_relation(self, command: UpsertRelationCommand) -> _PlannedState:
        source = self._require_point(command.course_id, command.source_knowledge_point_id)
        target = self._require_point(command.course_id, command.target_knowledge_point_id)
        self._require_active(source)
        self._require_active(target)
        relation_type, canonical_source, canonical_target = canonical_edge(
            command.relation_type,
            source.knowledge_point_id,
            target.knowledge_point_id,
        )
        validate_edge(relation_type, canonical_source, canonical_target)
        relation_identifier = ids.relation_id(
            command.course_id, canonical_source, relation_type.value, canonical_target
        )
        existing = self._store.get_relation(relation_identifier)
        if command.status is RelationStatus.CONFIRMED and not (
            existing is not None and existing.source_references
        ):
            raise GraphConflictError(
                "a confirmed relation needs source references from extraction"
            )
        return _PlannedState(
            payload=_RelationState(
                relation=existing,
                relation_id=relation_identifier,
                canonical_source_id=canonical_source,
                canonical_target_id=canonical_target,
                relation_type=relation_type,
                status=command.status,
                confidence=command.confidence,
            ),
            point_ids=(source.knowledge_point_id, target.knowledge_point_id),
            relation_ids=(relation_identifier,),
        )

    def _plan_relation_status(self, command: SetRelationStatusCommand) -> _PlannedState:
        relation = self._store.get_relation(command.relation_id)
        if relation is None or relation.course_id != command.course_id:
            raise GraphNotFoundError("knowledgeRelation", command.relation_id)
        if (
            command.status is RelationStatus.CONFIRMED
            and not relation.source_references
        ):
            raise GraphConflictError(
                "a confirmed relation needs source references from extraction"
            )
        return _PlannedState(
            payload=_RelationState(
                relation=relation,
                relation_id=relation.relation_id,
                canonical_source_id=relation.source_knowledge_point_id,
                canonical_target_id=relation.target_knowledge_point_id,
                relation_type=relation.relation_type,
                status=command.status,
                confidence=relation.confidence,
            ),
            point_ids=(
                relation.source_knowledge_point_id,
                relation.target_knowledge_point_id,
            ),
            relation_ids=(relation.relation_id,),
        )

    # -- 提交阶段 ---------------------------------------------------------
    def _commit_update(
        self, state: _UpdateState, version: str, now: datetime
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        point = state.point
        patch = state.patch
        before = {"knowledgePoint": _dump_point(point)}
        updates: dict[str, Any] = {"graph_version": version, "updated_at": now}

        renamed = state.new_name is not None
        if renamed:
            updates["name"] = state.new_name
        if state.aliases is not None:
            aliases = list(state.aliases)
            if renamed:
                aliases.append(point.name)
            updates["aliases"] = tuple(dict.fromkeys(aliases))
        elif renamed:
            updates["aliases"] = tuple(dict.fromkeys([*point.aliases, point.name]))

        if "description" in patch.model_fields_set:
            updates["description"] = patch.description
        if "chapter_id" in patch.model_fields_set:
            updates["chapter_id"] = patch.chapter_id
        if "weight" in patch.model_fields_set:
            updates["weight"] = patch.weight
        if patch.status is not None:
            updates["status"] = patch.status

        updated = point.model_copy(update=updates)
        self._store.upsert_point(updated)
        return before, {"knowledgePoint": _dump_point(updated)}

    def _commit_merge(
        self, state: _MergeState, version: str, now: datetime
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        canonical = state.canonical
        absorbed = state.absorbed
        absorbed_ids = {point.knowledge_point_id for point in absorbed}
        before = {
            "knowledgePoints": [
                _dump_point(canonical),
                *(_dump_point(point) for point in absorbed),
            ],
            "relations": [_dump_relation(relation) for relation in state.relations],
        }

        aliases = list(canonical.aliases)
        for point in absorbed:
            for name in (point.name, *point.aliases):
                key = norm.name_key(name)
                if key and norm.name_key(canonical.name) != key and all(
                    norm.name_key(existing) != key for existing in aliases
                ):
                    aliases.append(name)
        sources = list(canonical.source_references)
        for point in absorbed:
            sources = list(_union_sources(sources, point.source_references))
        descriptions = [
            text
            for text in (canonical.description, *(point.description for point in absorbed))
            if text
        ]
        confidences = [
            value
            for value in (canonical.confidence, *(point.confidence for point in absorbed))
            if value is not None
        ]
        weights = [
            value
            for value in (canonical.weight, *(point.weight for point in absorbed))
            if value is not None
        ]

        updated_canonical = canonical.model_copy(
            update={
                "aliases": tuple(dict.fromkeys(aliases)),
                "source_references": tuple(sources),
                "description": max(descriptions, key=len) if descriptions else None,
                "confidence": max(confidences) if confidences else None,
                "weight": max(weights) if weights else None,
                "graph_version": version,
                "updated_at": now,
            }
        )
        self._store.upsert_point(updated_canonical)

        merged_points = []
        for point in absorbed:
            merged = point.model_copy(
                update={
                    "status": KnowledgePointStatus.MERGED,
                    "merged_into": canonical.knowledge_point_id,
                    "graph_version": version,
                    "updated_at": now,
                }
            )
            self._store.upsert_point(merged)
            merged_points.append(merged)

        rewritten = self._rewire_relations(
            state.relations, absorbed_ids, canonical.knowledge_point_id, version, now
        )
        after = {
            "knowledgePoints": [
                _dump_point(updated_canonical),
                *(item.model_dump(mode="json") for item in merged_points),
            ],
            "relations": [_dump_relation(relation) for relation in rewritten],
        }
        return before, after

    def _rewire_relations(
        self,
        relations: tuple[KnowledgeRelation, ...],
        replaced_ids: set[str],
        replacement_id: str,
        version: str,
        now: datetime,
    ) -> list[KnowledgeRelation]:
        rewritten: list[KnowledgeRelation] = []
        for relation in relations:
            source_id = (
                replacement_id
                if relation.source_knowledge_point_id in replaced_ids
                else relation.source_knowledge_point_id
            )
            target_id = (
                replacement_id
                if relation.target_knowledge_point_id in replaced_ids
                else relation.target_knowledge_point_id
            )
            relation_type, canonical_source, canonical_target = canonical_edge(
                relation.relation_type, source_id, target_id
            )
            if canonical_source == canonical_target:
                # 合并后端点相同，语义退化为自环，直接移除。
                self._store.remove_relation(relation.relation_id)
                continue
            new_identifier = ids.relation_id(
                relation.course_id,
                canonical_source,
                relation_type.value,
                canonical_target,
            )
            if new_identifier == relation.relation_id:
                rewritten.append(relation)
                continue
            existing = self._store.get_relation(new_identifier)
            sources = relation.source_references
            confidence = relation.confidence
            status = relation.status
            created_at = relation.created_at
            if existing is not None:
                sources = _union_sources(sources, existing.source_references)
                confidence = max(
                    value
                    for value in (relation.confidence, existing.confidence, 0.0)
                    if value is not None
                )
                status = (
                    RelationStatus.CONFIRMED
                    if RelationStatus.CONFIRMED
                    in (relation.status, existing.status)
                    else relation.status
                )
                created_at = existing.created_at
            new_relation = relation.model_copy(
                update={
                    "relation_id": new_identifier,
                    "source_knowledge_point_id": canonical_source,
                    "target_knowledge_point_id": canonical_target,
                    "relation_type": relation_type,
                    "source_references": tuple(sources),
                    "confidence": confidence,
                    "status": status,
                    "graph_version": version,
                    "created_at": created_at,
                    "updated_at": now,
                }
            )
            self._store.upsert_relation(new_relation)
            self._store.remove_relation(relation.relation_id)
            rewritten.append(new_relation)
        return rewritten

    def _commit_split(
        self, state: _SplitState, version: str, now: datetime
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        origin = state.origin
        before = {
            "knowledgePoint": _dump_point(origin),
            "relations": [
                _dump_relation(relation) for relation in state.moved.values()
            ],
        }
        new_points: list[KnowledgePoint] = []
        rewritten: list[KnowledgeRelation] = []

        for part in state.parts:
            name = norm.normalize_display_name(part.name)
            new_identifier = ids.knowledge_point_id(origin.course_id, norm.name_key(name))
            point = KnowledgePoint(
                knowledge_point_id=new_identifier,
                course_id=origin.course_id,
                name=name,
                aliases=tuple(part.aliases),
                description=part.description or origin.description,
                chapter_id=part.chapter_id or origin.chapter_id,
                section_path=origin.section_path,
                weight=None,
                confidence=origin.confidence,
                status=part.status,
                source_references=origin.source_references,
                graph_version=version,
                created_at=now,
                updated_at=now,
                extraction=origin.extraction,
            )
            self._store.upsert_point(point)
            new_points.append(point)
            relations = tuple(state.moved[identifier] for identifier in part.relation_ids)
            rewritten.extend(
                self._rewire_relations(
                    relations, {origin.knowledge_point_id}, new_identifier, version, now
                )
            )

        updated_origin = origin.model_copy(
            update={"graph_version": version, "updated_at": now}
        )
        self._store.upsert_point(updated_origin)
        after = {
            "knowledgePoint": _dump_point(updated_origin),
            "newKnowledgePoints": [_dump_point(point) for point in new_points],
            "relations": [_dump_relation(relation) for relation in rewritten],
        }
        return before, after

    def _commit_disable(
        self, state: _DisableState, version: str, now: datetime
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        point = state.point
        before = {
            "knowledgePoint": _dump_point(point),
            "relations": [_dump_relation(relation) for relation in state.relations],
        }
        disabled = point.model_copy(
            update={
                "status": KnowledgePointStatus.DISABLED,
                "graph_version": version,
                "updated_at": now,
            }
        )
        self._store.upsert_point(disabled)
        rejected: list[KnowledgeRelation] = []
        for relation in state.relations:
            updated = relation.model_copy(
                update={
                    # 关系状态没有 DISABLED，级联失效统一记为教师否定。
                    "status": RelationStatus.REJECTED,
                    "graph_version": version,
                    "updated_at": now,
                }
            )
            self._store.upsert_relation(updated)
            rejected.append(updated)
        after = {
            "knowledgePoint": _dump_point(disabled),
            "relations": [_dump_relation(relation) for relation in rejected],
        }
        return before, after

    def _commit_upsert_relation(
        self,
        state: _RelationState,
        command: UpsertRelationCommand,
        version: str,
        now: datetime,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        existing = state.relation
        before = {
            "relation": _dump_relation(existing) if existing is not None else None
        }
        relation = KnowledgeRelation(
            relation_id=state.relation_id,
            course_id=command.course_id,
            source_knowledge_point_id=state.canonical_source_id,
            target_knowledge_point_id=state.canonical_target_id,
            relation_type=state.relation_type,
            confidence=(
                state.confidence
                if state.confidence is not None
                else (existing.confidence if existing is not None else None)
            ),
            status=state.status,
            source_references=(
                existing.source_references if existing is not None else ()
            ),
            graph_version=version,
            created_at=existing.created_at if existing is not None else now,
            updated_at=now,
            extraction=existing.extraction if existing is not None else None,
        )
        self._store.upsert_relation(relation)
        return before, {"relation": _dump_relation(relation)}

    def _commit_relation_status(
        self,
        state: _RelationState,
        command: SetRelationStatusCommand,
        version: str,
        now: datetime,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        relation = state.relation
        if relation is None:  # pragma: no cover - 校验阶段已保证存在
            raise GraphNotFoundError("knowledgeRelation", command.relation_id)
        before = {"relation": _dump_relation(relation)}
        updated = relation.model_copy(
            update={
                "status": command.status,
                "graph_version": version,
                "updated_at": now,
            }
        )
        self._store.upsert_relation(updated)
        return before, {"relation": _dump_relation(updated)}
