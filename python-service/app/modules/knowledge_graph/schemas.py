"""课程知识图谱的模块契约（知识点、关系、证据、版本与校核命令）。

字段语义沿用 `docs/contracts/python-data.md` 第 4 节：`knowledgePointId`、
`courseId`、`name`、`description`、`chapterId`、`weight`、`confidence`、`status`、
`sourceChunkIds`、`graphVersion`、`createdAt/updatedAt`，以及关系的
`relationId`、`sourceKnowledgePointId`、`targetKnowledgePointId`、`relationType`。
模块在此之上补充别名、章节路径、来源定位、抽取溯源和修订记录；新增字段属于
B 模块契约，冻结前需负责人确认。

关系方向统一约定（全项目只采用一种写法）：

- `PREREQUISITE`：起点是终点的先修知识，`A → B` 读作“A 是 B 的先修”。
- `SUCCESSOR`：与 `PREREQUISITE` 互逆，入库前折叠为反向的 `PREREQUISITE`。
- `CONTAINS`：起点包含终点，例如章节知识点包含子概念。
- `PART_OF`：与 `CONTAINS` 互逆，入库前折叠为反向的 `CONTAINS`。
- `RELATED`、`PARALLEL`：对称关系，按抽取顺序保存，不额外建反向边。

存储层只保留上述规范方向，避免同一语义同时存在正反两条边。
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import Field, JsonValue, computed_field, model_validator

from app.contracts.common import Contract, Identifier, NonNegativeInt, UTCTimestamp
from app.contracts.resources import (
    DocumentChunk,
    RetrievalEvidence,
    ResourceVersion,
    SourceLocator,
)

# 置信度是抽取可信程度，不是教师确认结论，因此统一限定在 0..1。
type Confidence = Annotated[float, Field(ge=0.0, le=1.0, allow_inf_nan=False)]
type CorrectionKindName = Literal[
    "UPDATE_POINT",
    "MERGE_POINTS",
    "SPLIT_POINT",
    "DISABLE_POINT",
    "UPSERT_RELATION",
    "SET_RELATION_STATUS",
]


class KnowledgePointStatus(StrEnum):
    """知识点状态。`MERGED`/`DISABLED` 只由教师校准写入，抽取不会直接产生。"""

    PENDING_CONFIRMATION = "PENDING_CONFIRMATION"
    CONFIRMED = "CONFIRMED"
    MERGED = "MERGED"
    DISABLED = "DISABLED"


class RelationStatus(StrEnum):
    """关系状态。`REJECTED` 表示教师否定了该关系，与“尚未确认”不同。"""

    PENDING_CONFIRMATION = "PENDING_CONFIRMATION"
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"


class RelationType(StrEnum):
    """首批关系类型；方向语义见模块文档，入库前统一折叠为规范方向。"""

    PREREQUISITE = "PREREQUISITE"
    SUCCESSOR = "SUCCESSOR"
    CONTAINS = "CONTAINS"
    PART_OF = "PART_OF"
    RELATED = "RELATED"
    PARALLEL = "PARALLEL"


class ExtractionProvenance(Contract):
    """抽取来源溯源：规则名或模型名、版本与提示词版本。"""

    extractor: Identifier
    extractor_version: Identifier
    model: str | None = None
    prompt_version: str | None = None


class SourceReference(Contract):
    """指向产生该知识点的文档块及其原文位置，用于 100% 来源可追溯。"""

    chunk_id: Identifier
    document_id: Identifier
    resource_id: Identifier
    resource_version: ResourceVersion
    source_locator: SourceLocator
    chunk_index: NonNegativeInt
    section_path: tuple[str, ...] = ()
    quote: str | None = None

    @classmethod
    def from_chunk(cls, chunk: DocumentChunk, *, quote: str | None = None) -> Self:
        """用标准文档块构造来源引用；不读取文档原文，也不访问 A 的存储。"""
        return cls(
            chunk_id=chunk.chunk_id,
            document_id=chunk.document_id,
            resource_id=chunk.resource_id,
            resource_version=chunk.resource_version,
            source_locator=chunk.source_locator,
            chunk_index=chunk.chunk_index,
            section_path=tuple(chunk.section_path or ()),
            quote=quote,
        )


class _DerivedSourceChunks(Contract):
    """接受下游回传的 `sourceChunkIds` 输入但不采用，它始终由来源引用派生。"""

    @model_validator(mode="before")
    @classmethod
    def _drop_derived_source_chunk_ids(cls, data: object) -> object:
        if isinstance(data, dict):
            return {
                key: value
                for key, value in data.items()
                if key not in ("sourceChunkIds", "source_chunk_ids")
            }
        return data


class KnowledgePoint(_DerivedSourceChunks):
    """规范知识点。`confidence` 反映抽取可信度，`status` 反映审核状态。"""

    knowledge_point_id: Identifier
    course_id: Identifier
    name: Annotated[str, Field(min_length=1, max_length=120)]
    aliases: tuple[str, ...] = ()
    description: str | None = None
    chapter_id: Identifier | None = None
    section_path: tuple[str, ...] = ()
    weight: Annotated[float, Field(ge=0.0)] | None = None
    confidence: Confidence | None = None
    status: KnowledgePointStatus
    source_references: tuple[SourceReference, ...] = ()
    graph_version: Identifier
    created_at: UTCTimestamp
    updated_at: UTCTimestamp
    extraction: ExtractionProvenance | None = None
    # 合并后指向吸收它的知识点；契约文档未定义该字段，属 B 模块扩展。
    merged_into: Identifier | None = None

    @computed_field(alias="sourceChunkIds")  # type: ignore[prop-decorator]
    @property
    def source_chunk_ids(self) -> tuple[str, ...]:
        """按出现顺序去重的来源块 ID，对齐 `python-data.md` 的字段名。"""
        seen: dict[str, None] = {}
        for reference in self.source_references:
            seen.setdefault(reference.chunk_id, None)
        return tuple(seen)

    @model_validator(mode="after")
    def merged_points_keep_target(self) -> Self:
        if self.status is KnowledgePointStatus.MERGED and not self.merged_into:
            raise ValueError("merged point must reference the absorbing knowledge point")
        return self

    @property
    def is_confirmed(self) -> bool:
        return self.status is KnowledgePointStatus.CONFIRMED

    @property
    def is_active(self) -> bool:
        """只有待确认和已确认节点参与查询；合并和废弃节点保留记录但不参与。"""
        return self.status in (
            KnowledgePointStatus.PENDING_CONFIRMATION,
            KnowledgePointStatus.CONFIRMED,
        )


class KnowledgeRelation(_DerivedSourceChunks):
    """知识点之间的有向关系。`direction` 恒为 source→target，避免方向歧义。"""

    relation_id: Identifier
    course_id: Identifier
    source_knowledge_point_id: Identifier
    target_knowledge_point_id: Identifier
    relation_type: RelationType
    direction: Literal["SOURCE_TO_TARGET"] = "SOURCE_TO_TARGET"
    confidence: Confidence | None = None
    status: RelationStatus
    source_references: tuple[SourceReference, ...] = ()
    graph_version: Identifier
    created_at: UTCTimestamp
    updated_at: UTCTimestamp
    extraction: ExtractionProvenance | None = None

    @computed_field(alias="sourceChunkIds")  # type: ignore[prop-decorator]
    @property
    def source_chunk_ids(self) -> tuple[str, ...]:
        seen: dict[str, None] = {}
        for reference in self.source_references:
            seen.setdefault(reference.chunk_id, None)
        return tuple(seen)

    @model_validator(mode="after")
    def endpoints_differ(self) -> Self:
        if self.source_knowledge_point_id == self.target_knowledge_point_id:
            raise ValueError("relation endpoints must differ")
        return self

    @property
    def is_confirmed(self) -> bool:
        return self.status is RelationStatus.CONFIRMED


class GraphPath(Contract):
    """一条从种子出发的关系路径，用于解释“为什么相关”。"""

    start_knowledge_point_id: Identifier
    end_knowledge_point_id: Identifier
    knowledge_point_ids: tuple[Identifier, ...]
    relation_ids: tuple[Identifier, ...] = ()
    relation_types: tuple[RelationType, ...] = ()

    @model_validator(mode="after")
    def path_is_consistent(self) -> Self:
        if len(self.knowledge_point_ids) < 1:
            raise ValueError("path must contain at least one knowledge point")
        if self.knowledge_point_ids[0] != self.start_knowledge_point_id:
            raise ValueError("path must start at startKnowledgePointId")
        if self.knowledge_point_ids[-1] != self.end_knowledge_point_id:
            raise ValueError("path must end at endKnowledgePointId")
        if len(self.knowledge_point_ids) != len(self.relation_ids) + 1:
            raise ValueError("path needs one relation per hop")
        if self.relation_types and len(self.relation_types) != len(self.relation_ids):
            raise ValueError("relationTypes must align with relationIds")
        return self


class NodeRelevance(Contract):
    """单个节点在本次证据中的相关性说明。"""

    knowledge_point_id: Identifier
    seed_knowledge_point_id: Identifier
    relation_hops: NonNegativeInt
    relation_types: tuple[RelationType, ...] = ()
    score: Confidence
    reason: Identifier


class GraphEvidence(Contract):
    """GraphRAG 证据：节点、边、路径、来源，外加可选的向量检索命中。"""

    evidence_id: Identifier
    course_id: Identifier
    query: str
    graph_version: Identifier
    seed_knowledge_point_ids: tuple[Identifier, ...] = ()
    nodes: tuple[KnowledgePoint, ...] = ()
    relations: tuple[KnowledgeRelation, ...] = ()
    paths: tuple[GraphPath, ...] = ()
    relevances: tuple[NodeRelevance, ...] = ()
    # 由 A 的检索服务返回，B 只透传，不复制向量检索实现。
    retrieval_evidences: tuple[RetrievalEvidence, ...] = ()
    truncated: bool = False
    warnings: tuple[str, ...] = ()

    @model_validator(mode="after")
    def references_resolve(self) -> Self:
        node_ids = {node.knowledge_point_id for node in self.nodes}
        relation_ids = {relation.relation_id for relation in self.relations}
        for path in self.paths:
            missing_nodes = set(path.knowledge_point_ids) - node_ids
            if missing_nodes:
                raise ValueError("path references knowledge points outside the evidence")
            if set(path.relation_ids) - relation_ids:
                raise ValueError("path references relations outside the evidence")
        return self


class GraphNode(Contract):
    """导出给前端渲染的节点，含布局无关的属性。"""

    node_id: Identifier
    name: str
    aliases: tuple[str, ...] = ()
    chapter_id: Identifier | None = None
    section_path: tuple[str, ...] = ()
    status: KnowledgePointStatus
    confidence: Confidence | None = None
    weight: Annotated[float, Field(ge=0.0)] | None = None
    degree: NonNegativeInt = 0
    pending_relation_count: NonNegativeInt = 0
    source_chunk_ids: tuple[Identifier, ...] = ()


class GraphEdge(Contract):
    """导出给前端渲染的边。`symmetric` 提示布局层是否需要画箭头。"""

    edge_id: Identifier
    source_node_id: Identifier
    target_node_id: Identifier
    relation_type: RelationType
    status: RelationStatus
    confidence: Confidence | None = None
    symmetric: bool = False
    source_chunk_ids: tuple[Identifier, ...] = ()


class KnowledgeGraphView(Contract):
    """某课程在某版本的图谱视图，可直接序列化给前端或其他模块。"""

    course_id: Identifier
    graph_version: Identifier
    nodes: tuple[GraphNode, ...] = ()
    edges: tuple[GraphEdge, ...] = ()
    pending_node_count: NonNegativeInt = 0
    pending_edge_count: NonNegativeInt = 0
    truncated: bool = False
    warnings: tuple[str, ...] = ()
    generated_at: UTCTimestamp


class PointCandidate(Contract):
    """抽取阶段的知识点候选，尚未分配图谱 ID。"""

    course_id: Identifier
    name: Annotated[str, Field(min_length=1, max_length=120)]
    aliases: tuple[str, ...] = ()
    description: str | None = None
    chapter_id: Identifier | None = None
    section_path: tuple[str, ...] = ()
    confidence: Confidence
    source_references: tuple[SourceReference, ...] = ()
    extraction: ExtractionProvenance


class RelationCandidate(Contract):
    """抽取阶段的关系候选，端点用名称表示，对齐后再解析为 ID。"""

    source_name: str
    target_name: str
    relation_type: RelationType
    confidence: Confidence
    evidence_text: str | None = None
    source_references: tuple[SourceReference, ...] = ()
    extraction: ExtractionProvenance


class ExtractionResult(Contract):
    """一次抽取的候选集合；不写库，也不改变任何状态。"""

    course_id: Identifier
    chunks_processed: NonNegativeInt
    points: tuple[PointCandidate, ...] = ()
    relations: tuple[RelationCandidate, ...] = ()
    warnings: tuple[str, ...] = ()
    extractor: Identifier
    extractor_version: Identifier


class AlignmentReason(StrEnum):
    EXACT_NAME = "EXACT_NAME"
    ALIAS_MATCH = "ALIAS_MATCH"
    NAME_SIMILARITY = "NAME_SIMILARITY"
    DESCRIPTION_SIMILARITY = "DESCRIPTION_SIMILARITY"
    SAME_SECTION = "SAME_SECTION"
    SHARED_SOURCE = "SHARED_SOURCE"


class AlignmentMerge(Contract):
    """一个合并结果（或合并候选）及其理由。"""

    canonical_point_id: Identifier
    canonical_name: str
    merged_point_ids: tuple[Identifier, ...] = ()
    merged_names: tuple[str, ...] = ()
    similarity: Confidence
    reasons: tuple[AlignmentReason, ...] = ()
    already_existing: bool = False


class AlignmentBlocked(Contract):
    """被拒绝的对齐，记录原因以便教师复核跨课程或跨章节同名术语。"""

    left_name: str
    right_name: str
    similarity: Confidence
    reason: Literal["CROSS_COURSE", "BELOW_THRESHOLD"]
    detail: str | None = None


class AlignmentReport(Contract):
    merges: tuple[AlignmentMerge, ...] = ()
    blocked: tuple[AlignmentBlocked, ...] = ()
    alias_conflicts: tuple[str, ...] = ()


class GraphBuildResult(Contract):
    """一次图谱构建的结果摘要。"""

    course_id: Identifier
    graph_version: Identifier
    chunks_processed: NonNegativeInt
    point_count: NonNegativeInt
    relation_count: NonNegativeInt
    pending_point_count: NonNegativeInt
    pending_relation_count: NonNegativeInt
    merged_point_count: NonNegativeInt
    alignment_merges: tuple[AlignmentMerge, ...] = ()
    warnings: tuple[str, ...] = ()
    duration_ms: NonNegativeInt
    idempotent_replay: bool = False


class PendingGraphItems(Contract):
    """待确认队列：低置信度候选和未审核结果。"""

    course_id: Identifier
    graph_version: Identifier
    points: tuple[KnowledgePoint, ...] = ()
    relations: tuple[KnowledgeRelation, ...] = ()
    total_points: NonNegativeInt = 0
    total_relations: NonNegativeInt = 0


class GraphQueryResult(Contract):
    """子图查询结果。默认不含待确认数据，`pending_included` 表明本次是否放行。"""

    course_id: Identifier
    graph_version: Identifier
    requested_depth: NonNegativeInt
    nodes: tuple[KnowledgePoint, ...] = ()
    relations: tuple[KnowledgeRelation, ...] = ()
    truncated: bool = False
    pending_included: bool = False
    warnings: tuple[str, ...] = ()


class PathReport(Contract):
    """先修或后继路径查询结果。"""

    course_id: Identifier
    knowledge_point_id: Identifier
    direction: Literal["PREREQUISITE", "SUCCESSOR"]
    max_depth: NonNegativeInt
    paths: tuple[GraphPath, ...] = ()
    nodes: tuple[KnowledgePoint, ...] = ()
    relations: tuple[KnowledgeRelation, ...] = ()
    truncated: bool = False
    graph_version: Identifier


class KnowledgePointMatch(Contract):
    """供 C（题目知识点匹配）使用的匹配结果。"""

    query: str
    knowledge_point: KnowledgePoint
    score: Confidence
    matched_on: Literal["NAME", "ALIAS", "DESCRIPTION", "GRAPH"]


class KnowledgePointMatchResult(Contract):
    course_id: Identifier
    query: str
    matches: tuple[KnowledgePointMatch, ...] = ()
    graph_version: Identifier


class CorrectionActor(Contract):
    """发起校准的人员标识。权限和审核流程由 Java 负责，此处仅用于审计。"""

    user_id: Identifier
    request_id: Identifier | None = None


class PointPatch(Contract):
    """知识点局部更新；只提交需要改动的字段。"""

    name: Annotated[str, Field(min_length=1, max_length=120)] | None = None
    aliases: tuple[str, ...] | None = None
    description: str | None = None
    chapter_id: Identifier | None = None
    weight: Annotated[float, Field(ge=0.0)] | None = None
    status: KnowledgePointStatus | None = None

    @property
    def is_empty(self) -> bool:
        return not self.model_fields_set


class UpdatePointCommand(Contract):
    kind: Literal["UPDATE_POINT"] = "UPDATE_POINT"
    course_id: Identifier
    knowledge_point_id: Identifier
    changes: PointPatch
    reason: str | None = None


class SplitPointPart(Contract):
    """拆分产物的定义；`relation_ids` 指从原点迁移到新点的关系。"""

    name: Annotated[str, Field(min_length=1, max_length=120)]
    aliases: tuple[str, ...] = ()
    description: str | None = None
    chapter_id: Identifier | None = None
    status: KnowledgePointStatus = KnowledgePointStatus.PENDING_CONFIRMATION
    relation_ids: tuple[Identifier, ...] = ()


class MergePointsCommand(Contract):
    kind: Literal["MERGE_POINTS"] = "MERGE_POINTS"
    course_id: Identifier
    canonical_point_id: Identifier
    merged_point_ids: tuple[Identifier, ...]
    reason: str | None = None

    @model_validator(mode="after")
    def has_sources(self) -> Self:
        if not self.merged_point_ids:
            raise ValueError("mergedPointIds must not be empty")
        if self.canonical_point_id in self.merged_point_ids:
            raise ValueError("canonical point cannot merge into itself")
        if len(set(self.merged_point_ids)) != len(self.merged_point_ids):
            raise ValueError("mergedPointIds must be unique")
        return self


class SplitPointCommand(Contract):
    kind: Literal["SPLIT_POINT"] = "SPLIT_POINT"
    course_id: Identifier
    knowledge_point_id: Identifier
    parts: tuple[SplitPointPart, ...]
    reason: str | None = None

    @model_validator(mode="after")
    def has_distinct_parts(self) -> Self:
        if not self.parts:
            raise ValueError("parts must not be empty")
        names = [part.name for part in self.parts]
        if len(set(names)) != len(names):
            raise ValueError("part names must be unique")
        moved = [relation for part in self.parts for relation in part.relation_ids]
        if len(set(moved)) != len(moved):
            raise ValueError("a relation can only move to one part")
        return self


class DisablePointCommand(Contract):
    kind: Literal["DISABLE_POINT"] = "DISABLE_POINT"
    course_id: Identifier
    knowledge_point_id: Identifier
    cascade_relations: bool = True
    reason: str | None = None


class UpsertRelationCommand(Contract):
    """新增或修正一条关系；同一规范方向重复提交会更新而不是新增。"""

    kind: Literal["UPSERT_RELATION"] = "UPSERT_RELATION"
    course_id: Identifier
    source_knowledge_point_id: Identifier
    target_knowledge_point_id: Identifier
    relation_type: RelationType
    status: RelationStatus = RelationStatus.PENDING_CONFIRMATION
    confidence: Confidence | None = None
    reason: str | None = None


class SetRelationStatusCommand(Contract):
    kind: Literal["SET_RELATION_STATUS"] = "SET_RELATION_STATUS"
    course_id: Identifier
    relation_id: Identifier
    status: RelationStatus
    reason: str | None = None


type GraphCorrectionCommand = Annotated[
    UpdatePointCommand
    | MergePointsCommand
    | SplitPointCommand
    | DisablePointCommand
    | UpsertRelationCommand
    | SetRelationStatusCommand,
    Field(discriminator="kind"),
]


class GraphRevision(Contract):
    """一次校准的审计记录：变更前后快照、影响范围和产生的图谱版本。"""

    revision_id: Identifier
    course_id: Identifier
    kind: CorrectionKindName
    graph_version_before: Identifier
    graph_version_after: Identifier
    actor: CorrectionActor
    reason: str | None = None
    before: dict[str, JsonValue] | None = None
    after: dict[str, JsonValue] | None = None
    affected_knowledge_point_ids: tuple[Identifier, ...] = ()
    affected_relation_ids: tuple[Identifier, ...] = ()
    occurred_at: UTCTimestamp
    idempotency_key: str | None = None
