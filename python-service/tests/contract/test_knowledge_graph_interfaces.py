"""B 模块跨模块接口契约测试（团队"接口对齐"）。

与 `test_knowledge_graph_contracts.py` 的分工：
- 那个文件验证 B 自身的输出契约（camelCase、方向、来源、导出可渲染等）；
- 本文件验证 B 与 A / C / D / Java / Agent 之间的消费与映射，以及当前"公共契约
  不擅自改动"的边界。

覆盖方向：
  A → B：公共 `DocumentChunk` 与 A 模块扩展 Chunk 都能被 B 消费，来源与版本保留；
  B → C：`KnowledgePoint` 可映射为 C 的 `KnowledgePointTag`（字段改名 + 状态映射）；
  B → D：`KnowledgeRelation` 投影为 D 的 `KnowledgeRelationInput` 并驱动先修归因；
  Java → B：六类校准命令的 JSON 形状、修订记录的前后快照与审计字段；
  B → Agent/前端：`GraphEvidence` 可解释、`KnowledgeGraphView` 可渲染；
  样例文件 `docs/fixtures/knowledge-graph.json` 必须由真实代码生成且可回读。
"""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

from app.contracts.resources import DocumentChunk, RetrievalEvidence
from app.modules.knowledge_engine.schemas import (
    DocumentChunk as ExtendedDocumentChunk,
)
from app.modules.knowledge_graph.errors import (
    GraphConflictError,
    GraphNotFoundError,
    GraphValidationError,
)
from app.modules.knowledge_graph.schemas import (
    CorrectionActor,
    GraphCorrectionCommand,
    GraphEvidence,
    GraphQueryResult,
    GraphRevision,
    KnowledgeGraphView,
    KnowledgePoint,
    KnowledgePointMatchResult,
    KnowledgePointStatus,
    KnowledgeRelation,
    PathReport,
    RelationStatus,
    RelationType,
    SourceReference,
    UpdatePointCommand,
)
from app.modules.knowledge_graph.service import KnowledgeGraphService
from app.modules.knowledge_graph.settings import KnowledgeGraphSettings
from app.modules.learning_analytics.schemas import (
    AnswerRecord,
    KnowledgeRelationInput,
    LearningAnalysisInput,
)
from app.modules.learning_analytics.service import LearningService
from app.modules.question_ai.schemas import (
    KnowledgePointStatus as CPointStatus,
    KnowledgePointTag,
)
from tests.knowledge_graph.conftest import FixedClock, make_chunk
from tests.knowledge_graph.interface_fixture import (
    FIXTURE_PATH,
    SAMPLE_NOW,
    build_interface_fixture,
    sample_retrieval_evidence,
)

FIXTURE: Path = FIXTURE_PATH
COURSE_ID = "course-ds-demo"
ACTOR = CorrectionActor(user_id="teacher-001", request_id="req-kg-20261216-001")

# B 的 KnowledgePointStatus → C 的 KnowledgePointStatus 映射（与 C 的契约测试、
# docs/features/knowledge-graph/INTERFACES.md §6.2 保持一致）。
_GRAPH_TO_TAG_STATUS: dict[str, CPointStatus] = {
    "CONFIRMED": CPointStatus.CONFIRMED,
    "PENDING_CONFIRMATION": CPointStatus.PENDING_CONFIRM,
    "MERGED": CPointStatus.DEPRECATED,
    "DISABLED": CPointStatus.DEPRECATED,
}


@pytest.fixture(scope="module")
def samples() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _service() -> KnowledgeGraphService:
    return KnowledgeGraphService(
        settings=KnowledgeGraphSettings(), clock=FixedClock(SAMPLE_NOW)
    )


# ───────────────────────── 样例文件 ─────────────────────────


def test_fixture_is_generated_from_real_code(samples: dict) -> None:
    """样例必须与生成器输出一致，防止手写或与代码漂移。"""
    assert samples == build_interface_fixture()


def test_fixture_samples_parse_as_b_models(samples: dict) -> None:
    DocumentChunk.model_validate(samples["aToB_documentChunk"])
    SourceReference.model_validate(samples["bSourceReference"])
    KnowledgePoint.model_validate(samples["bToC_knowledgePoint"])
    KnowledgeRelation.model_validate(samples["bToC_knowledgeRelation"])
    KnowledgePointMatchResult.model_validate(samples["bToC_matchResult"])
    PathReport.model_validate(samples["bToD_pathReport"])
    GraphQueryResult.model_validate(samples["bToD_subgraph"])
    GraphEvidence.model_validate(samples["bToAgent_graphEvidence"])
    KnowledgeGraphView.model_validate(samples["bToFrontend_knowledgeGraphView"])
    GraphRevision.model_validate(samples["bToJava_graphRevision"])

    adapter = TypeAdapter(GraphCorrectionCommand)
    command = adapter.validate_python(samples["javaToB_updatePointCommand"])
    assert isinstance(command, UpdatePointCommand)


# ───────────────────────── A → B ─────────────────────────


def test_a_document_chunk_is_consumed_with_source_reference(samples: dict) -> None:
    chunk = DocumentChunk.model_validate(samples["aToB_documentChunk"])
    source = SourceReference.from_chunk(chunk)

    # 字符串版本保留前导零；来源定位与章节路径原样保留
    assert source.chunk_id == chunk.chunk_id
    assert source.resource_version == "03"
    assert source.source_locator.page_start == 1
    assert source.section_path == ("第1章 递归",)
    assert source == SourceReference.model_validate(samples["bSourceReference"])


def test_a_extended_document_chunk_can_be_consumed_by_b(samples: dict) -> None:
    """A 的模块扩展 Chunk（带 Chunk Set 版本）可直接交给 B，A 公开字段不变。"""
    public = DocumentChunk.model_validate(samples["aToB_documentChunk"])
    extended = ExtendedDocumentChunk(
        **public.model_dump(by_alias=True, mode="json"),
        chunk_set_id="chunkset-kg-sample-01",
        chunk_config_hash="cfg-kg-sample-01",
    )
    assert extended.to_public() == public

    service = _service()
    result = service.build_graph([extended])
    assert result.chunks_processed == 1
    assert result.point_count > 0

    point = service.store.list_points(COURSE_ID)[0]
    assert point.source_references[0].chunk_id == public.chunk_id
    assert point.source_references[0].resource_version == "03"


def test_a_retrieval_evidence_is_passed_through_unchanged() -> None:
    service = _service()
    service.build_graph(
        [
            make_chunk(
                "递归是一种通过函数调用自身来解决问题的方法。",
                chunk_id="chunk-kg-agent-001",
                chapter_id="ch-recursion",
                section_path=("第1章 递归",),
            )
        ]
    )
    point = service.store.find_points(COURSE_ID, "递归")[0]
    service.confirm_knowledge_point(COURSE_ID, point.knowledge_point_id, actor=ACTOR)

    evidence = sample_retrieval_evidence()
    result = service.find_evidence(
        COURSE_ID, "递归", retrieval_evidences=(evidence,)
    )
    assert result.retrieval_evidences == (evidence,)
    assert isinstance(result.retrieval_evidences[0], RetrievalEvidence)


# ───────────────────────── B → C ─────────────────────────


def _tag_from_graph(point: KnowledgePoint) -> KnowledgePointTag:
    return KnowledgePointTag(
        kp_id=point.knowledge_point_id,
        name=point.name,
        course_id=point.course_id,
        chapter_path=list(point.section_path),
        weight=point.weight,
        confidence=point.confidence or 0.0,
        status=_GRAPH_TO_TAG_STATUS[point.status.value],
    )


def test_b_knowledge_point_maps_to_c_tag(samples: dict) -> None:
    point = KnowledgePoint.model_validate(samples["bToC_knowledgePoint"])
    tag = _tag_from_graph(point)

    assert tag.kp_id == point.knowledge_point_id
    assert tag.name == point.name
    assert tag.chapter_path == ["第3章 树"]
    assert tag.status is CPointStatus.CONFIRMED
    assert point.aliases == ("BST",)
    payload = tag.model_dump(mode="json", by_alias=True)
    assert payload["kpId"] == point.knowledge_point_id
    assert payload["chapterPath"] == ["第3章 树"]


@pytest.mark.parametrize(
    ("graph_status", "tag_status"),
    [
        (KnowledgePointStatus.PENDING_CONFIRMATION, CPointStatus.PENDING_CONFIRM),
        (KnowledgePointStatus.CONFIRMED, CPointStatus.CONFIRMED),
        (KnowledgePointStatus.MERGED, CPointStatus.DEPRECATED),
        (KnowledgePointStatus.DISABLED, CPointStatus.DEPRECATED),
    ],
)
def test_b_point_status_maps_to_c_enum(
    graph_status: KnowledgePointStatus, tag_status: CPointStatus
) -> None:
    assert _GRAPH_TO_TAG_STATUS[graph_status.value] is tag_status


# ───────────────────────── B → D ─────────────────────────


def test_b_relation_projects_to_d_relation_input(samples: dict) -> None:
    relation = KnowledgeRelation.model_validate(samples["bToC_knowledgeRelation"])
    projected = KnowledgeRelationInput(
        relation_id=relation.relation_id,
        source_knowledge_point_id=relation.source_knowledge_point_id,
        target_knowledge_point_id=relation.target_knowledge_point_id,
        relation_type=relation.relation_type.value,
        status=relation.status.value,
    )
    assert projected.relation_type == "PREREQUISITE"
    assert projected.status == "CONFIRMED"


def test_d_relation_input_requires_field_projection(samples: dict) -> None:
    """D 的输入是 5 字段投影（extra=forbid），B 的完整对象不能整包塞进去。"""
    with pytest.raises(ValidationError):
        KnowledgeRelationInput.model_validate(samples["bToC_knowledgeRelation"])


def test_d_relation_input_has_no_contains_today(samples: dict) -> None:
    """当前缺口：D 的 relationType 只接受 PREREQUISITE/RELATED/PARALLEL。

    这是待负责人确认的事项（INTERFACES.md §8）。如果 D 扩大枚举，请同步更新
    本测试与文档。
    """
    subgraph = GraphQueryResult.model_validate(samples["bToD_subgraph"])
    contains = next(
        relation
        for relation in subgraph.relations
        if relation.relation_type is RelationType.CONTAINS
    )
    with pytest.raises(ValidationError):
        KnowledgeRelationInput(
            relation_id=contains.relation_id,
            source_knowledge_point_id=contains.source_knowledge_point_id,
            target_knowledge_point_id=contains.target_knowledge_point_id,
            relation_type=contains.relation_type.value,
            status=contains.status.value,
        )


def test_b_prerequisite_relation_drives_d_analysis(samples: dict) -> None:
    """B 的先修关系（source→target）喂给 D，能产出先修归因，方向一致。"""
    report = PathReport.model_validate(samples["bToD_pathReport"])
    weak_id = report.knowledge_point_id
    prerequisite = next(
        relation
        for relation in report.relations
        if relation.relation_type is RelationType.PREREQUISITE
        and relation.target_knowledge_point_id == weak_id
    )
    prereq_id = prerequisite.source_knowledge_point_id
    assert prereq_id == next(
        node.knowledge_point_id for node in report.nodes if node.name == "递归"
    )

    d_relation = KnowledgeRelationInput(
        relation_id=prerequisite.relation_id,
        source_knowledge_point_id=prereq_id,
        target_knowledge_point_id=weak_id,
        relation_type=prerequisite.relation_type.value,
        status=prerequisite.status.value,
    )
    records = (
        AnswerRecord(
            answer_record_id="ar-1",
            exam_id="exam-1",
            question_id="q-1",
            submitted_at_ms=1000,
            is_correct=False,
            earned_score=0.0,
            max_score=2.0,
            duration_seconds=30,
            difficulty="easy",
            knowledge_point_ids=(weak_id,),
        ),
        AnswerRecord(
            answer_record_id="ar-2",
            exam_id="exam-1",
            question_id="q-2",
            submitted_at_ms=2000,
            is_correct=False,
            earned_score=0.0,
            max_score=2.0,
            duration_seconds=30,
            difficulty="easy",
            knowledge_point_ids=(prereq_id,),
        ),
    )
    analysis = LearningService(minimum_samples=1).analyze(
        LearningAnalysisInput(
            course_id=report.course_id,
            scope="STUDENT",
            answer_records=records,
            knowledge_relations=(d_relation,),
        )
    )
    finding = next(
        item
        for item in analysis.prerequisite_findings
        if item.weak_knowledge_point_id == weak_id
    )
    assert finding.prerequisite_knowledge_point_id == prereq_id
    assert finding.relation_id == prerequisite.relation_id
    assert finding.possible_upstream_cause is True


# ───────────────────────── Java → B ─────────────────────────


def test_java_update_command_round_trips_from_json(samples: dict) -> None:
    command = TypeAdapter(GraphCorrectionCommand).validate_python(
        samples["javaToB_updatePointCommand"]
    )
    assert isinstance(command, UpdatePointCommand)
    assert command.kind == "UPDATE_POINT"
    assert command.changes.status is KnowledgePointStatus.CONFIRMED
    assert command.reason == "教师确认"
    # 最小字段集：Kind、课程/知识点与 patch 内的非空字段
    assert "changes" in samples["javaToB_updatePointCommand"]
    assert "description" not in samples["javaToB_updatePointCommand"]["changes"]


def test_b_revision_records_before_after_and_actor(samples: dict) -> None:
    revision = GraphRevision.model_validate(samples["bToJava_graphRevision"])
    assert revision.kind == "UPDATE_POINT"
    assert revision.graph_version_before != revision.graph_version_after
    assert revision.before["knowledgePoint"]["status"] == "PENDING_CONFIRMATION"
    assert revision.after["knowledgePoint"]["status"] == "CONFIRMED"
    assert revision.actor.user_id == "teacher-001"
    assert revision.idempotency_key == "kg-sample-corr-001"


@pytest.mark.parametrize(
    "payload",
    [
        {
            "kind": "UPDATE_POINT",
            "courseId": "course-ds-demo",
            "knowledgePointId": "kp-a",
            "changes": {"description": "新的定义"},
        },
        {
            "kind": "MERGE_POINTS",
            "courseId": "course-ds-demo",
            "canonicalPointId": "kp-a",
            "mergedPointIds": ["kp-b"],
            "reason": "同义合并",
        },
        {
            "kind": "SPLIT_POINT",
            "courseId": "course-ds-demo",
            "knowledgePointId": "kp-a",
            "parts": [{"name": "树的遍历"}],
        },
        {
            "kind": "DISABLE_POINT",
            "courseId": "course-ds-demo",
            "knowledgePointId": "kp-a",
        },
        {
            "kind": "UPSERT_RELATION",
            "courseId": "course-ds-demo",
            "sourceKnowledgePointId": "kp-a",
            "targetKnowledgePointId": "kp-b",
            "relationType": "SUCCESSOR",
        },
        {
            "kind": "SET_RELATION_STATUS",
            "courseId": "course-ds-demo",
            "relationId": "rel-a",
            "status": "REJECTED",
        },
    ],
)
def test_java_correction_command_shapes_are_accepted(payload: dict) -> None:
    command = TypeAdapter(GraphCorrectionCommand).validate_python(payload)
    assert command.kind == payload["kind"]


def test_correction_actor_is_audit_only_keyword() -> None:
    signature = inspect.signature(KnowledgeGraphService.apply_correction)
    assert signature.parameters["actor"].kind is inspect.Parameter.KEYWORD_ONLY
    assert signature.parameters["actor"].default is inspect.Parameter.empty
    # B 不接收 principal / "已授权" 标志，权限由 Java 校验
    assert "principal" not in signature.parameters


# ───────────────────────── B → Agent / 前端 ─────────────────────────


def test_agent_evidence_sample_is_explainable(samples: dict) -> None:
    evidence = GraphEvidence.model_validate(samples["bToAgent_graphEvidence"])
    assert evidence.paths and evidence.relevances
    node_ids = {node.knowledge_point_id for node in evidence.nodes}
    for path in evidence.paths:
        assert set(path.knowledge_point_ids) <= node_ids
        assert len(path.knowledge_point_ids) == len(path.relation_ids) + 1
    assert all(node.source_chunk_ids for node in evidence.nodes)
    assert all(relation.source_chunk_ids for relation in evidence.relations)
    assert evidence.retrieval_evidences == (sample_retrieval_evidence(),)
    assert evidence.retrieval_evidences[0].evidence_id == "ev-sample-001"


def test_agent_facing_methods_and_safe_defaults() -> None:
    expected = {
        "match_knowledge_points": ("course_id", "query"),
        "prerequisites": ("knowledge_point_id",),
        "query_subgraph": ("course_id", "knowledge_point_ids"),
        "find_evidence": ("course_id", "question"),
    }
    for name, required in expected.items():
        signature = inspect.signature(getattr(KnowledgeGraphService, name))
        for parameter in required:
            assert parameter in signature.parameters, f"{name} 缺少 {parameter}"
        pending = signature.parameters["include_pending"]
        assert pending.kind is inspect.Parameter.KEYWORD_ONLY
        assert pending.default is False, f"{name} 必须默认排除待确认数据"
    evidence_signature = inspect.signature(KnowledgeGraphService.find_evidence)
    assert "retrieval_evidences" in evidence_signature.parameters


def test_frontend_view_sample_is_renderable(samples: dict) -> None:
    view = KnowledgeGraphView.model_validate(samples["bToFrontend_knowledgeGraphView"])
    assert view.nodes and view.edges
    node_ids = {node.node_id for node in view.nodes}
    for edge in view.edges:
        assert edge.source_node_id in node_ids
        assert edge.target_node_id in node_ids
        assert edge.relation_type not in (RelationType.SUCCESSOR, RelationType.PART_OF)
        assert edge.symmetric is (
            edge.relation_type in (RelationType.RELATED, RelationType.PARALLEL)
        )
    assert view.pending_node_count == sum(
        1 for node in view.nodes if node.status is KnowledgePointStatus.PENDING_CONFIRMATION
    )
    assert view.pending_edge_count == sum(
        1 for edge in view.edges if edge.status is RelationStatus.PENDING_CONFIRMATION
    )
    payload = json.loads(view.model_dump_json())
    node = payload["nodes"][0]
    for key in ("nodeId", "name", "status", "degree", "sourceChunkIds"):
        assert key in node
    assert "x" not in node and "position" not in payload


# ───────────────────────── 异常语义 ─────────────────────────


def test_error_types_for_common_failures() -> None:
    service = _service()
    with pytest.raises(GraphNotFoundError):
        service.get_knowledge_point("kp_missing")
    with pytest.raises(GraphValidationError):
        service.build_graph([])
    with pytest.raises(GraphValidationError):
        service.build_graph(
            [
                make_chunk("栈是一种后进先出的线性表。", chunk_id="c-1"),
                make_chunk("队列是一种先进先出的线性表。", chunk_id="c-2", course_id="other"),
            ]
        )

    service.build_graph(
        [make_chunk("栈是一种后进先出的线性表。", chunk_id="chunk-kg-err-001")]
    )
    point = service.store.find_points(COURSE_ID, "栈")[0]
    service.apply_correction(
        UpdatePointCommand(
            course_id=COURSE_ID,
            knowledge_point_id=point.knowledge_point_id,
            changes={"description": "只允许在一端插入删除的线性表"},
        ),
        actor=ACTOR,
    )
    with pytest.raises(GraphConflictError):
        # 已经确认过的节点不能通过 UPDATE_POINT 改成 DISABLED
        service.apply_correction(
            UpdatePointCommand(
                course_id=COURSE_ID,
                knowledge_point_id=point.knowledge_point_id,
                changes={"status": "DISABLED"},
            ),
            actor=ACTOR,
        )
