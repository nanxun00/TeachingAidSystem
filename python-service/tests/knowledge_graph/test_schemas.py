"""模块契约：字段名、枚举、方向声明与校验规则。"""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.modules.knowledge_graph.schemas import (
    Confidence,
    GraphEvidence,
    GraphPath,
    KnowledgePointStatus,
    PointPatch,
    RelationStatus,
    RelationType,
    UpdatePointCommand,
)
from tests.knowledge_graph.conftest import make_point, make_relation, make_source


def test_knowledge_point_serializes_documented_camel_case_fields() -> None:
    payload = json.loads(make_point().model_dump_json())
    for field in (
        "knowledgePointId",
        "courseId",
        "name",
        "status",
        "graphVersion",
        "createdAt",
        "updatedAt",
        "sourceReferences",
    ):
        assert field in payload
    # sourceChunkIds 由来源引用派生，字段名与 python-data.md 一致。
    assert payload["sourceChunkIds"] == ["chunk-test-1"]


def test_knowledge_relation_serializes_documented_fields() -> None:
    payload = json.loads(make_relation().model_dump_json())
    for field in (
        "relationId",
        "courseId",
        "sourceKnowledgePointId",
        "targetKnowledgePointId",
        "relationType",
        "confidence",
        "status",
        "sourceChunkIds",
        "graphVersion",
    ):
        assert field in payload
    assert payload["direction"] == "SOURCE_TO_TARGET"


def test_point_status_enum_matches_contract_document() -> None:
    assert {item.value for item in KnowledgePointStatus} == {
        "PENDING_CONFIRMATION",
        "CONFIRMED",
        "MERGED",
        "DISABLED",
    }


def test_relation_status_enum_matches_contract_document() -> None:
    assert {item.value for item in RelationStatus} == {
        "PENDING_CONFIRMATION",
        "CONFIRMED",
        "REJECTED",
    }


def test_relation_type_enum_covers_first_batch() -> None:
    assert {item.value for item in RelationType} == {
        "PREREQUISITE",
        "SUCCESSOR",
        "CONTAINS",
        "PART_OF",
        "RELATED",
        "PARALLEL",
    }


def test_merged_point_requires_target() -> None:
    with pytest.raises(ValidationError):
        make_point(status=KnowledgePointStatus.MERGED)


def test_relation_rejects_identical_endpoints() -> None:
    with pytest.raises(ValidationError):
        make_relation(targetKnowledgePointId="kp_a")


def test_confidence_bounds() -> None:
    with pytest.raises(ValidationError):
        make_point(confidence=1.5)
    with pytest.raises(ValidationError):
        make_point(confidence=-0.1)
    assert Confidence.__value__.__metadata__  # 类型别名仍携带 0..1 约束


def test_timestamp_requires_timezone() -> None:
    with pytest.raises(ValidationError):
        make_point(created_at=datetime(2026, 3, 1))


def test_path_consistency_rules() -> None:
    path = GraphPath(
        startKnowledgePointId="kp_a",
        endKnowledgePointId="kp_b",
        knowledgePointIds=("kp_a", "kp_b"),
        relationIds=("rel_1",),
        relationTypes=(RelationType.PREREQUISITE,),
    )
    assert path.knowledge_point_ids == ("kp_a", "kp_b")
    with pytest.raises(ValidationError):
        GraphPath(
            startKnowledgePointId="kp_a",
            endKnowledgePointId="kp_b",
            knowledgePointIds=("kp_a", "kp_b"),
        )
    with pytest.raises(ValidationError):
        GraphPath(
            startKnowledgePointId="kp_b",
            endKnowledgePointId="kp_b",
            knowledgePointIds=("kp_a", "kp_b"),
            relationIds=("rel_1",),
        )


def test_evidence_rejects_path_outside_nodes() -> None:
    point = make_point()
    relation = make_relation(sourceKnowledgePointId=point.knowledge_point_id)
    with pytest.raises(ValidationError):
        GraphEvidence(
            evidenceId="ev_1",
            courseId=point.course_id,
            query="递归是什么",
            graph_version="v1",
            nodes=(point,),
            relations=(relation,),
            paths=(
                GraphPath(
                    startKnowledgePointId=point.knowledge_point_id,
                    endKnowledgePointId="kp_missing",
                    knowledgePointIds=(point.knowledge_point_id, "kp_missing"),
                    relationIds=(relation.relation_id,),
                ),
            ),
        )


def test_correction_command_union_is_discriminated() -> None:
    from pydantic import TypeAdapter

    from app.modules.knowledge_graph.schemas import GraphCorrectionCommand

    adapter = TypeAdapter(GraphCorrectionCommand)
    command = adapter.validate_python(
        {
            "kind": "UPDATE_POINT",
            "courseId": "course-ds-demo",
            "knowledgePointId": "kp_test",
            "changes": {"description": "新的定义"},
        }
    )
    assert isinstance(command, UpdatePointCommand)
    assert command.changes.description == "新的定义"
    assert command.changes.is_empty is False
    assert PointPatch().is_empty is True


def test_source_reference_keeps_resource_version_string() -> None:
    source = make_source()
    assert source.resource_version == "03"
    assert source.source_locator.page_start == 1
    assert source.chunk_id == "chunk-test-1"
    assert isinstance(make_relation().source_references, tuple)
    assert make_point(created_at=datetime(2026, 3, 1, tzinfo=UTC)).created_at.year == 2026
