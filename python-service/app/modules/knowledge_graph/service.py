"""`KnowledgeGraphService`：课程知识图谱模块的公开入口。

其他 Python 模块只通过本 Service 使用图谱能力：C 取知识点匹配与关系，D 取先修
路径和子图，后续 Agent/GraphRAG 取 `GraphEvidence`。模块内部通过 Service 调用，
不通过 HTTP 自调用；也不访问 A/C/D 的数据库或内部实现。

权限说明：课程归属、教师身份和审核流程由 Java 负责。本 Service 的 `actor` 只写入
审计记录，不做授权判断，也不信任调用方传来的“已授权”标志。
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

from app.contracts.resources import DocumentChunk, RetrievalEvidence
from app.modules.knowledge_graph.alignment.resolver import CandidateAligner
from app.modules.knowledge_graph.clock import Clock, utc_now
from app.modules.knowledge_graph.errors import GraphValidationError
from app.modules.knowledge_graph.extraction.llm import (
    ModelBackedExtractor,
    StructuredExtractionModel,
)
from app.modules.knowledge_graph.extraction.pipeline import (
    RuleBasedExtractor,
    merge_extractions,
)
from app.modules.knowledge_graph.query.graph_query import GraphQuery
from app.modules.knowledge_graph.retrieval.graph_rag import GraphRetriever
from app.modules.knowledge_graph.schemas import (
    AlignmentReport,
    CorrectionActor,
    DisablePointCommand,
    ExtractionResult,
    GraphBuildResult,
    GraphCorrectionCommand,
    GraphEvidence,
    GraphPath,
    GraphQueryResult,
    GraphRevision,
    KnowledgeGraphView,
    KnowledgePoint,
    KnowledgePointMatchResult,
    KnowledgePointStatus,
    KnowledgeRelation,
    PendingGraphItems,
    PointPatch,
    PointCandidate,
    PathReport,
    RelationStatus,
    RelationType,
    SetRelationStatusCommand,
    UpsertRelationCommand,
    UpdatePointCommand,
)
from app.modules.knowledge_graph.settings import KnowledgeGraphSettings
from app.modules.knowledge_graph.storage.base import GraphStore
from app.modules.knowledge_graph.storage.memory import InMemoryGraphStore
from app.modules.knowledge_graph.storage.neo4j import Neo4jDriverExecutor, Neo4jGraphStore
from app.modules.knowledge_graph.workflows.build import GraphBuilder, KnowledgeExtractor
from app.modules.knowledge_graph.workflows.corrections import GraphCorrections

_PENDING_POINT_STATUSES = (KnowledgePointStatus.PENDING_CONFIRMATION,)
_PENDING_RELATION_STATUSES = (RelationStatus.PENDING_CONFIRMATION,)

# 与仓库其他模块一致使用 teaching_aid 命名空间；只记录标识与计数，不记录正文。
logger = logging.getLogger("teaching_aid.knowledge_graph")


class _CompositeExtractor:
    """把规则抽取与模型抽取的候选合并成一路，供构建工作流使用。"""

    def __init__(self, extractors: Sequence[KnowledgeExtractor]) -> None:
        if not extractors:
            raise GraphValidationError("at least one extractor is required")
        self._extractors = tuple(extractors)
        self.name = "+".join(extractor.name for extractor in self._extractors)
        self.version = "+".join(
            dict.fromkeys(extractor.version for extractor in self._extractors)
        )

    def extract(self, chunks: Sequence[DocumentChunk]) -> ExtractionResult:
        if len(self._extractors) == 1:
            return self._extractors[0].extract(chunks)
        return merge_extractions(
            *(extractor.extract(chunks) for extractor in self._extractors)
        )


def create_neo4j_store(settings: KnowledgeGraphSettings) -> Neo4jGraphStore:
    """按配置创建 Neo4j 存储；依赖与实例需负责人确认后再在装配层调用。"""
    if not (settings.neo4j_uri and settings.neo4j_user and settings.neo4j_password):
        raise GraphValidationError("neo4j uri, user and password must all be configured")
    executor = Neo4jDriverExecutor(
        uri=settings.neo4j_uri,
        user=settings.neo4j_user,
        password=settings.neo4j_password,
        database=settings.neo4j_database,
    )
    return Neo4jGraphStore(executor)


class KnowledgeGraphService:
    """知识点与关系的抽取、对齐、构建、查询、校准和证据检索。"""

    def __init__(
        self,
        *,
        store: GraphStore | None = None,
        settings: KnowledgeGraphSettings | None = None,
        clock: Clock | None = None,
        extractor: KnowledgeExtractor | None = None,
        model: StructuredExtractionModel | None = None,
        include_rules: bool = True,
    ) -> None:
        self._settings = settings or KnowledgeGraphSettings()
        self._store = store or InMemoryGraphStore()
        self._clock = clock or utc_now
        self._aligner = CandidateAligner(self._settings)

        extractors: list[KnowledgeExtractor] = []
        if model is not None:
            extractors.append(ModelBackedExtractor(model))
        if include_rules or not extractors:
            extractors.append(RuleBasedExtractor())
        if extractor is not None:
            extractors.append(extractor)
        self._extractor = _CompositeExtractor(extractors)

        self._builder = GraphBuilder(
            self._store,
            settings=self._settings,
            extractor=self._extractor,
            aligner=self._aligner,
            clock=self._clock,
        )
        self._corrections = GraphCorrections(
            self._store, settings=self._settings, clock=self._clock
        )
        self._query = GraphQuery(self._store, self._settings, clock=self._clock)
        self._retriever = GraphRetriever(self._store, self._settings)

    # -- 信息 -------------------------------------------------------------
    @property
    def settings(self) -> KnowledgeGraphSettings:
        return self._settings

    @property
    def store(self) -> GraphStore:
        return self._store

    # -- 抽取与对齐 -------------------------------------------------------
    def extract_candidates(self, chunks: Sequence[DocumentChunk]) -> ExtractionResult:
        """只做抽取：返回候选与告警，不写库、不改变状态。"""
        return self._extractor.extract(chunks)

    def align_candidates(
        self, candidates: Sequence[PointCandidate]
    ) -> AlignmentReport:
        """对候选做实体对齐，返回合并结果、被阻断的对齐和别名冲突。"""
        return self._aligner.align(candidates)

    # -- 构建 -------------------------------------------------------------
    def build_graph(
        self,
        chunks: Sequence[DocumentChunk],
        *,
        idempotency_key: str | None = None,
    ) -> GraphBuildResult:
        """抽取、对齐并写入图谱；重复提交返回首次结果。"""
        result = self._builder.build(chunks, idempotency_key=idempotency_key)
        logger.info(
            "knowledge graph built course=%s version=%s chunks=%d points=%d"
            " relations=%d pending_points=%d pending_relations=%d replay=%s",
            result.course_id,
            result.graph_version,
            result.chunks_processed,
            result.point_count,
            result.relation_count,
            result.pending_point_count,
            result.pending_relation_count,
            result.idempotent_replay,
        )
        return result

    # -- 待确认与校准 -----------------------------------------------------
    def list_pending(
        self,
        course_id: str,
        *,
        limit: int = 200,
        chapter_id: str | None = None,
        min_confidence: float | None = None,
        max_confidence: float | None = None,
    ) -> PendingGraphItems:
        """返回待确认队列，可按章节与置信度区间筛选，供教师校准页面分页展示。"""
        if (
            min_confidence is not None
            and max_confidence is not None
            and min_confidence > max_confidence
        ):
            raise GraphValidationError("minConfidence must not exceed maxConfidence")

        def in_range(confidence: float | None) -> bool:
            value = confidence or 0.0
            if min_confidence is not None and value < min_confidence:
                return False
            if max_confidence is not None and value > max_confidence:
                return False
            return True

        points = [
            point
            for point in self._store.list_points(course_id)
            if point.status in _PENDING_POINT_STATUSES
            and (chapter_id is None or point.chapter_id == chapter_id)
            and in_range(point.confidence)
        ]
        relations = [
            relation
            for relation in self._store.list_relations(
                course_id, statuses=_PENDING_RELATION_STATUSES
            )
            if in_range(relation.confidence)
        ]
        points.sort(key=lambda item: (-(item.confidence or 0.0), item.knowledge_point_id))
        relations.sort(
            key=lambda item: (-(item.confidence or 0.0), item.relation_id)
        )
        return PendingGraphItems(
            course_id=course_id,
            graph_version=self._store.current_version(course_id),
            points=tuple(points[:limit]),
            relations=tuple(relations[:limit]),
            total_points=len(points),
            total_relations=len(relations),
        )

    def confirm_knowledge_point(
        self,
        course_id: str,
        knowledge_point_id: str,
        *,
        actor: CorrectionActor,
        reason: str | None = None,
        idempotency_key: str | None = None,
    ) -> GraphRevision:
        """教师确认一个知识点；无来源的节点不允许确认。"""
        return self.apply_correction(
            UpdatePointCommand(
                course_id=course_id,
                knowledge_point_id=knowledge_point_id,
                changes=PointPatch(status=KnowledgePointStatus.CONFIRMED),
                reason=reason,
            ),
            actor=actor,
            idempotency_key=idempotency_key,
        )

    def set_relation_status(
        self,
        course_id: str,
        relation_id: str,
        status: RelationStatus,
        *,
        actor: CorrectionActor,
        reason: str | None = None,
        idempotency_key: str | None = None,
    ) -> GraphRevision:
        """教师确认或否定一条关系。"""
        return self.apply_correction(
            SetRelationStatusCommand(
                course_id=course_id,
                relation_id=relation_id,
                status=status,
                reason=reason,
            ),
            actor=actor,
            idempotency_key=idempotency_key,
        )

    def add_relation(
        self,
        course_id: str,
        source_knowledge_point_id: str,
        target_knowledge_point_id: str,
        relation_type: RelationType,
        *,
        actor: CorrectionActor,
        status: RelationStatus = RelationStatus.PENDING_CONFIRMATION,
        confidence: float | None = None,
        reason: str | None = None,
        idempotency_key: str | None = None,
    ) -> GraphRevision:
        """新增或修正关系；方向等价写法会折叠为规范边。"""
        return self.apply_correction(
            UpsertRelationCommand(
                course_id=course_id,
                source_knowledge_point_id=source_knowledge_point_id,
                target_knowledge_point_id=target_knowledge_point_id,
                relation_type=relation_type,
                status=status,
                confidence=confidence,
                reason=reason,
            ),
            actor=actor,
            idempotency_key=idempotency_key,
        )

    def disable_knowledge_point(
        self,
        course_id: str,
        knowledge_point_id: str,
        *,
        actor: CorrectionActor,
        cascade_relations: bool = True,
        reason: str | None = None,
        idempotency_key: str | None = None,
    ) -> GraphRevision:
        """废弃知识点，并按需级联把相关关系标为已否定。"""
        return self.apply_correction(
            DisablePointCommand(
                course_id=course_id,
                knowledge_point_id=knowledge_point_id,
                cascade_relations=cascade_relations,
                reason=reason,
            ),
            actor=actor,
            idempotency_key=idempotency_key,
        )

    def apply_correction(
        self,
        command: GraphCorrectionCommand,
        *,
        actor: CorrectionActor,
        idempotency_key: str | None = None,
    ) -> GraphRevision:
        """执行教师校准命令并返回带前后快照的修订记录。"""
        revision = self._corrections.apply(
            command, actor=actor, idempotency_key=idempotency_key
        )
        logger.info(
            "graph revision applied course=%s kind=%s version=%s revision=%s request_id=%s",
            revision.course_id,
            revision.kind,
            revision.graph_version_after,
            revision.revision_id,
            actor.request_id,
        )
        return revision

    def list_revisions(self, course_id: str) -> tuple[GraphRevision, ...]:
        return tuple(self._store.list_revisions(course_id))

    # -- 查询 -------------------------------------------------------------
    def get_knowledge_point(
        self, knowledge_point_id: str, *, course_id: str | None = None
    ) -> KnowledgePoint:
        point = self._query.get_point(knowledge_point_id)
        if course_id is not None and point.course_id != course_id:
            raise GraphValidationError("knowledge point does not belong to the course")
        return point

    def query_subgraph(
        self,
        course_id: str,
        knowledge_point_ids: Sequence[str],
        *,
        depth: int | None = None,
        relation_types: Sequence[RelationType] | None = None,
        include_pending: bool = False,
        max_nodes: int | None = None,
    ) -> GraphQueryResult:
        """查询种子知识点周围的子图；默认不含待确认数据。"""
        return self._query.subgraph(
            course_id,
            knowledge_point_ids,
            depth=depth,
            relation_types=relation_types,
            include_pending=include_pending,
            max_nodes=max_nodes,
        )

    def list_knowledge_points(
        self,
        course_id: str,
        *,
        chapter_id: str | None = None,
        include_pending: bool = False,
    ) -> tuple[KnowledgePoint, ...]:
        """按课程/章节列出可见知识点；默认只返回已确认节点。"""
        statuses = (
            (KnowledgePointStatus.CONFIRMED, KnowledgePointStatus.PENDING_CONFIRMATION)
            if include_pending
            else (KnowledgePointStatus.CONFIRMED,)
        )
        return tuple(
            point
            for point in self._store.list_points(course_id)
            if point.status in statuses
            and (chapter_id is None or point.chapter_id == chapter_id)
        )

    def find_path(
        self,
        source_knowledge_point_id: str,
        target_knowledge_point_id: str,
        *,
        max_depth: int | None = None,
        relation_types: Sequence[RelationType] | None = None,
        include_pending: bool = False,
    ) -> GraphPath | None:
        """两个知识点之间的最短关系路径，用于解释“它们为什么相关”。"""
        return self._query.shortest_path(
            source_knowledge_point_id,
            target_knowledge_point_id,
            max_depth=max_depth,
            relation_types=relation_types,
            include_pending=include_pending,
        )

    def prerequisites(
        self,
        knowledge_point_id: str,
        *,
        max_depth: int | None = None,
        include_pending: bool = False,
    ) -> PathReport:
        """查询先修路径，供 D 做薄弱点归因。"""
        return self._query.prerequisites(
            knowledge_point_id,
            max_depth=max_depth,
            include_pending=include_pending,
        )

    def successors(
        self,
        knowledge_point_id: str,
        *,
        max_depth: int | None = None,
        include_pending: bool = False,
    ) -> PathReport:
        """查询后继路径。"""
        return self._query.successors(
            knowledge_point_id,
            max_depth=max_depth,
            include_pending=include_pending,
        )

    def list_relations(
        self, course_id: str, *, include_pending: bool = False
    ) -> tuple[KnowledgeRelation, ...]:
        """列出课程关系；默认只返回已确认关系。"""
        statuses = (
            (RelationStatus.CONFIRMED, RelationStatus.PENDING_CONFIRMATION)
            if include_pending
            else (RelationStatus.CONFIRMED,)
        )
        return tuple(self._store.list_relations(course_id, statuses=statuses))

    def match_knowledge_points(
        self,
        course_id: str,
        query: str,
        *,
        limit: int = 3,
        include_pending: bool = False,
    ) -> KnowledgePointMatchResult:
        """供 C 做知识点匹配。"""
        return self._retriever.match_knowledge_points(
            course_id, query, limit=limit, include_pending=include_pending
        )

    # -- GraphRAG 与导出 --------------------------------------------------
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
        """返回 GraphRAG 证据；向量证据由 A 的检索服务提供后透传。"""
        return self._retriever.find_evidence(
            course_id,
            question,
            seed_ids=seed_ids,
            max_depth=max_depth,
            relation_types=relation_types,
            include_pending=include_pending,
            retrieval_evidences=retrieval_evidences,
        )

    def export_graph(
        self,
        course_id: str,
        *,
        include_pending: bool = True,
        chapter_id: str | None = None,
    ) -> KnowledgeGraphView:
        """导出前端可渲染的节点与边。"""
        return self._query.export(
            course_id, include_pending=include_pending, chapter_id=chapter_id
        )


__all__ = [
    "KnowledgeGraphService",
    "StructuredExtractionModel",
    "create_neo4j_store",
]
