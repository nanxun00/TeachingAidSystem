"""Enrich an authorized answer snapshot using the public B and A services."""

import asyncio

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import RetrievalEvidence
from app.core.exceptions import AuthorizationError, ConflictError, DependencyUnavailableError
from app.modules.knowledge_engine.retrieval.service import RetrievalApplicationService
from app.modules.knowledge_graph.errors import GraphNotFoundError
from app.modules.knowledge_graph.schemas import KnowledgePointStatus, RelationStatus, RelationType
from app.modules.knowledge_graph.service import KnowledgeGraphService
from app.modules.learning_analytics.schemas import (
    KnowledgeRelationInput,
    LearningAnalysisInput,
    LearningAnalysisReport,
)
from app.modules.learning_analytics.service import LearningService


async def analyze_course(
    data: LearningAnalysisInput,
    *,
    authorized_course_id: str,
    principal: VerifiedUserContext,
    graph: KnowledgeGraphService,
    retrieval: RetrievalApplicationService,
    learning: LearningService | None = None,
    timeout_seconds: float = 5.0,
) -> LearningAnalysisReport:
    """Caller verifies student/class scope. Refresh relations and resources from services."""
    if data.course_id != authorized_course_id:
        raise AuthorizationError("课程不在本次授权范围内")
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive")
    service = learning or LearningService()
    snapshot = data.model_copy(update={
        "knowledge_relations": (), "resource_evidence_by_knowledge_point": {},
    })
    initial = service.analyze(snapshot)
    if not initial.weaknesses:
        return initial

    relations: dict[str, KnowledgeRelationInput] = {}
    evidence: dict[str, tuple[RetrievalEvidence, ...]] = {}
    warnings: list[str] = []
    version = None
    for finding in initial.weaknesses:
        key = finding.knowledge_point_id
        try:
            async with asyncio.timeout(timeout_seconds):
                result = await asyncio.to_thread(
                    graph.query_subgraph, data.course_id, [key], depth=1,
                    relation_types=[RelationType.PREREQUISITE], include_pending=False,
                )
        except (TimeoutError, DependencyUnavailableError):
            warnings.append(f"{key} 的图谱查询暂不可用。")
            continue
        except GraphNotFoundError:
            warnings.append(f"{key} 未匹配到课程知识点，跳过相关推荐。")
            continue
        if result.course_id != data.course_id or any(
            node.course_id != data.course_id for node in result.nodes
        ) or any(edge.course_id != data.course_id for edge in result.relations):
            raise AuthorizationError("图谱课程与授权范围不一致")
        if version is not None and version != result.graph_version:
            raise ConflictError("分析期间图谱版本发生变化，请重试")
        version = result.graph_version
        if result.truncated or result.warnings:
            warnings.append(f"{key} 的图谱查询可能不完整。")
        nodes = {n.knowledge_point_id: n for n in result.nodes
                 if n.status == KnowledgePointStatus.CONFIRMED}
        if key not in nodes:
            warnings.append(f"{key} 缺少已确认节点，跳过相关推荐。")
            continue
        for edge in result.relations:
            if (edge.relation_type == RelationType.PREREQUISITE
                    and edge.status == RelationStatus.CONFIRMED
                    and edge.target_knowledge_point_id == key
                    and edge.source_knowledge_point_id in nodes):
                relations[edge.relation_id] = KnowledgeRelationInput(
                    relation_id=edge.relation_id,
                    source_knowledge_point_id=edge.source_knowledge_point_id,
                    target_knowledge_point_id=key,
                    relation_type="PREREQUISITE", status="CONFIRMED",
                )
        try:
            async with asyncio.timeout(timeout_seconds):
                hits = await retrieval.search(
                    nodes[key].name, course_id=data.course_id, principal=principal,
                )
        except (TimeoutError, DependencyUnavailableError):
            warnings.append(f"{key} 的资料检索暂不可用。")
            continue
        if hits.course_id != data.course_id:
            raise AuthorizationError("检索结果课程与授权范围不一致")
        located = tuple(
            hit for hit in hits.evidences
            if hit.content.strip() and hit.source_locator.model_dump(exclude_none=True)
        )
        if located:
            evidence[key] = located
        else:
            warnings.append(f"{key} 未检索到可定位的课程资料。")
        if hits.warnings:
            warnings.append(f"{key} 的检索结果可能不完整。")

    report = service.analyze(snapshot.model_copy(update={
        "knowledge_relations": tuple(relations.values()),
        "resource_evidence_by_knowledge_point": evidence,
    }))
    return report.model_copy(update={"warnings": report.warnings + tuple(warnings)})
