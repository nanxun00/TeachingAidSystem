"""合成资料验证 Python 属性、JSON 边界、任务事件和跨模块溯源字段。"""

import json
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.contracts.common import Envelope, ErrorEnvelope, Page
from app.contracts.resources import (
    DocumentChunk, ObjectRef, ParsedDocument, ResourceRef, RetrievalEvidence, RetrievalResult,
    SourceLocator,
)
from app.contracts.tasks import AITask, TaskAccepted, TaskEvent


def test_envelopes_required_fields_and_nullable_page() -> None:
    page = Page[str](items=[], page=1, page_size=4, total=None, has_next=False)
    model = Envelope[Page[str]]
    result = model(code="SUCCESS", message="ok", data=page, request_id="req-1")
    wire = json.loads(result.model_dump_json())
    assert wire == {"code": "SUCCESS", "message": "ok", "requestId": "req-1", "data": {
        "items": [], "page": 1, "pageSize": 4, "total": None, "hasNext": False,
    }}
    assert model.model_validate_json(result.model_dump_json()) == result
    for key in wire:
        with pytest.raises(ValidationError):
            model.model_validate({k: v for k, v in wire.items() if k != key})
    with pytest.raises(ValidationError):
        model.model_validate({**wire, "code": "OK"})
    assert model.model_validate(wire | {"data": None}).data is None
    with pytest.raises(ValidationError):
        Envelope.model_validate(wire | {"data": ["flat array"]})
    for invalid in ({"page": 0}, {"pageSize": 0}, {"total": -1}):
        with pytest.raises(ValidationError):
            Page[str].model_validate(wire["data"] | invalid)
    del wire["data"]["total"]
    with pytest.raises(ValidationError):
        model.model_validate(wire)
    err = ErrorEnvelope.model_validate({
        "code": "RESOURCE_NOT_FOUND", "message": "Resource not found", "data": None,
        "requestId": "req-1", "details": [{"field": "resourceId", "reason": "not_found"}],
    })
    assert err.model_dump(mode="json")["details"] == [{"field": "resourceId", "reason": "not_found"}]
    with pytest.raises(ValidationError):
        ErrorEnvelope.model_validate(err.model_dump() | {"data": {}})


def test_resource_document_and_evidence_preserve_version_and_locator() -> None:
    ref = ResourceRef.model_validate({
        "courseId": "course", "resourceId": "res", "resourceVersion": "03", "resourceType": "SLIDES",
        "objectRef": {"bucket": "demo", "objectKey": "slides"}, "fileName": "a.ppt", "mimeType": "x",
    })
    doc = ParsedDocument(
        resource_id=ref.resource_id, resource_version=ref.resource_version, course_id=ref.course_id,
        document_id="doc", parser_name="parser", parser_version="1", status="SUCCEEDED",
        sections=[{"title": "intro"}], created_at=datetime(2026, 12, 1, tzinfo=UTC),
    )
    assert ParsedDocument.model_validate_json(doc.model_dump_json()) == doc
    assert ResourceRef.model_validate_json(ref.model_dump_json()) == ref
    chunk = DocumentChunk(
        chunk_id="ch", content="test",
        source_locator=SourceLocator(
            slide_start=2,
            slide_end=3,
            bounding_box=[0.1, 0.2, 0.3, 0.4],
        ),
        resource_id=doc.resource_id, resource_version=doc.resource_version, document_id=doc.document_id,
        course_id=doc.course_id, chunk_index=0, content_hash="digest", created_at=doc.created_at,
        chunk_set_id="chunkset", chunk_config_hash="config", chunker_name="split",
        chunker_version="1",
    )
    # 模拟检索从解析块生成证据，逐项比对内容、资源版本与位置，防止引用指向另一版原文。
    shared = {
        "chunk_id",
        "content",
        "resource_id",
        "resource_version",
        "course_id",
        "chapter_id",
        "source_locator",
    }
    evidence = RetrievalEvidence(
        **chunk.model_dump(include=shared), evidence_id="ev", retrieval_trace_id="trace", rank=1,
    )
    assert evidence.model_dump(include=shared) == chunk.model_dump(include=shared)
    assert evidence.resource_version == "03"
    result = RetrievalResult(
        query="find", course_id=ref.course_id, evidences=[evidence], strategy="demo",
        index_version="v1", embedding_model_version=None, duration_ms=0, warnings=[],
    )
    assert RetrievalResult.model_validate_json(result.model_dump_json()) == result
    assert DocumentChunk.model_validate_json(chunk.model_dump_json()) == chunk
    assert chunk.source_locator.bounding_box == [0.1, 0.2, 0.3, 0.4]
    with pytest.raises(ValidationError):
        SourceLocator.model_validate({"pageStart": 5, "pageEnd": 1})
    with pytest.raises(ValidationError):
        ObjectRef.model_validate({"bucket": "demo"})
    with pytest.raises(ValidationError):
        ResourceRef.model_validate(ref.model_dump() | {"resourceVersion": True})


def test_task_contract_round_trip_normalizes_utc_and_preserves_null() -> None:
    accepted = TaskAccepted(task_id="t", status="QUEUED", status_url="/t", events_url="/t/events")
    assert TaskAccepted.model_validate_json(accepted.model_dump_json()) == accepted
    body = {
        "taskId": "t", "taskType": "demo", "status": "PENDING", "ownerUserId": "u",
        "idempotencyKey": "k", "attempt": 0, "maxAttempts": 1, "progress": None,
        "createdAt": "2026-12-01T08:00:00+08:00", "updatedAt": "2026-12-01T00:00:00Z",
    }
    task = AITask.model_validate(body)
    assert AITask.model_validate_json(task.model_dump_json()) == task
    assert task.created_at == task.updated_at
    assert task.model_dump(mode="json")["createdAt"] == "2026-12-01T00:00:00Z"
    for invalid in ({"status": "queued"}, {"progress": 101}, {"createdAt": 0},
                    {"updatedAt": "2026-12-01T00:00:00"}, {"createdAt": None}):
        with pytest.raises(ValidationError):
            AITask.model_validate(body | invalid)


@pytest.mark.parametrize(("kind", "payload"), [
    ("TASK_CREATED", {}), ("READY", {}), ("PROGRESS", {}), ("WAITING_APPROVAL", {}),
    ("CLOSE", {}), ("DELTA", {"text": "part"}), ("FINAL", {"resultRef": "draft"}),
    ("ERROR", {"code": "DEPENDENCY_UNAVAILABLE", "message": "unavailable"}),
])
def test_event_payload_matches_event_type(kind: str, payload: dict[str, str]) -> None:
    body = {"taskId": "t", "eventId": "e", "eventType": kind, "sequence": 1,
            "occurredAt": "2026-12-01T00:00:00Z", "payload": payload}
    event = TaskEvent.model_validate(body)
    assert TaskEvent.model_validate_json(event.model_dump_json()) == event
    with pytest.raises(ValidationError):
        TaskEvent.model_validate(body | {"payload": {} if payload else {"text": "x"}})
