"""Tests for the provisional Document task HTTP adapter."""

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import httpx
import pytest

from app.api.dependencies import get_document_principal
from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ObjectRef, ParsedDocument, ResourceRef
from app.core.config import Settings
from app.main import create_app
from app.modules.knowledge_engine.document.access import DocumentAccessPolicy
from app.modules.knowledge_engine.document.repository import (
    InMemoryDocumentRepository,
)
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)
from app.modules.knowledge_engine.document.task import (
    InMemoryDocumentTaskStore,
)


CREATED_AT = datetime(2026, 12, 7, 15, 0, tzinfo=UTC)


def make_principal(
    *,
    tenant_id: str = "tenant-a",
    user_id: str = "teacher-1",
) -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id=user_id,
        roles=("teacher",),
        permissions=("resource:read",),
        tenant_id=tenant_id,
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT.replace(year=2027),
        request_id="request-http",
        session_id=None,
    )


def make_resource() -> ResourceRef:
    return ResourceRef(
        resource_id="http-resource",
        resource_version="01",
        course_id="course-2026",
        chapter_id=None,
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/http-source.md",
        ),
        file_name="http-source.md",
        mime_type="text/markdown",
    )


class AllowPolicy(DocumentAccessPolicy):
    async def ensure_can_ingest(
        self,
        principal: VerifiedUserContext,
        resource: ResourceRef,
    ) -> None:
        return None

    async def ensure_can_read(
        self,
        principal: VerifiedUserContext,
        document: ParsedDocument,
    ) -> None:
        return None


class UnusedReader:
    async def read(self, resource: ResourceRef) -> bytes:
        raise AssertionError("status query must not read resource content")


class StaticReader:
    async def read(self, resource: ResourceRef) -> bytes:
        return "# SSE\n\n事件流测试正文。".encode()


class StaticPrincipalResolver:
    async def resolve(self, task: object) -> VerifiedUserContext:
        return make_principal()


def make_service(
    *,
    reader: UnusedReader | StaticReader | None = None,
) -> DocumentApplicationService:
    return DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        access_policy=AllowPolicy(),
        content_reader=reader or UnusedReader(),
        task_store=InMemoryDocumentTaskStore(),
        principal_resolver=StaticPrincipalResolver(),
        clock=lambda: CREATED_AT,
    )


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def http_client() -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(
        Settings(_env_file=None, app_env="test"),
        include_document_routes=True,
    )
    app.dependency_overrides[get_document_principal] = make_principal
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        yield client


@pytest.mark.anyio
async def test_get_document_task_returns_public_envelope(
    http_client: httpx.AsyncClient,
) -> None:
    app = http_client._transport.app
    service = make_service()
    app.state.document_service = service
    accepted = await service.submit_ingestion(
        make_resource(),
        make_principal(),
        idempotency_key="http-query",
    )

    response = await http_client.get(
        f"/api/v1/internal/tasks/{accepted.task_id}",
        headers={"X-Request-ID": "document-query-1"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["code"] == "SUCCESS"
    assert body["requestId"] == response.headers["x-request-id"]
    assert body["data"]["taskId"] == accepted.task_id
    assert body["data"]["status"] == "QUEUED"
    assert body["data"]["resourceRef"]["resourceId"] == "http-resource"


@pytest.mark.anyio
async def test_submit_document_ingestion_returns_accepted_task(
    http_client: httpx.AsyncClient,
) -> None:
    http_client._transport.app.state.document_service = make_service()
    resource = make_resource()

    response = await http_client.post(
        "/api/v1/internal/resources/http-resource/ingestion-tasks",
        json=resource.model_dump(mode="json", by_alias=True),
        headers={
            "X-Request-ID": "document-submit-1",
            "Idempotency-Key": "http-submit",
        },
    )

    assert response.status_code == 202
    body = response.json()
    assert body["code"] == "SUCCESS"
    assert body["requestId"] == response.headers["x-request-id"]
    assert body["data"]["status"] == "QUEUED"
    assert body["data"]["taskId"]
    assert body["data"]["statusUrl"].endswith(body["data"]["taskId"])


@pytest.mark.anyio
async def test_submit_document_ingestion_requires_matching_resource_path(
    http_client: httpx.AsyncClient,
) -> None:
    http_client._transport.app.state.document_service = make_service()
    resource = make_resource()

    response = await http_client.post(
        "/api/v1/internal/resources/another-resource/ingestion-tasks",
        json=resource.model_dump(mode="json", by_alias=True),
        headers={"Idempotency-Key": "http-mismatch"},
    )

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert "another-resource" not in response.text


@pytest.mark.anyio
async def test_submit_document_ingestion_conflicts_on_changed_payload(
    http_client: httpx.AsyncClient,
) -> None:
    http_client._transport.app.state.document_service = make_service()
    first_resource = make_resource()
    first = await http_client.post(
        "/api/v1/internal/resources/http-resource/ingestion-tasks",
        json=first_resource.model_dump(mode="json", by_alias=True),
        headers={"Idempotency-Key": "http-conflict"},
    )
    assert first.status_code == 202

    changed = first_resource.model_copy(update={"resource_version": "02"})
    conflict = await http_client.post(
        "/api/v1/internal/resources/http-resource/ingestion-tasks",
        json=changed.model_dump(mode="json", by_alias=True),
        headers={"Idempotency-Key": "http-conflict"},
    )
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "CONFLICT"


@pytest.mark.anyio
async def test_submit_document_ingestion_requires_idempotency_key(
    http_client: httpx.AsyncClient,
) -> None:
    http_client._transport.app.state.document_service = make_service()

    response = await http_client.post(
        "/api/v1/internal/resources/http-resource/ingestion-tasks",
        json=make_resource().model_dump(mode="json", by_alias=True),
    )

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.anyio
async def test_document_http_reports_missing_service_dependency() -> None:
    app = create_app(
        Settings(_env_file=None, app_env="test"),
        include_document_routes=True,
    )
    app.dependency_overrides[get_document_principal] = make_principal

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            "/api/v1/internal/tasks/task-1",
            headers={"X-Request-ID": "document-no-service"},
        )

    assert response.status_code == 503
    assert response.json()["code"] == "DEPENDENCY_UNAVAILABLE"


@pytest.mark.anyio
async def test_document_http_requires_authenticated_principal() -> None:
    app = create_app(
        Settings(_env_file=None, app_env="test"),
        include_document_routes=True,
    )
    app.state.document_service = make_service()

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            "/api/v1/internal/tasks/task-1",
            headers={"X-Request-ID": "document-unauthenticated"},
        )

    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHENTICATED"


@pytest.mark.anyio
async def test_get_document_task_rejects_another_tenant(
    http_client: httpx.AsyncClient,
) -> None:
    app = http_client._transport.app
    service = make_service()
    app.state.document_service = service
    accepted = await service.submit_ingestion(
        make_resource(),
        make_principal(),
        idempotency_key="http-other-tenant",
    )
    app.dependency_overrides[get_document_principal] = (
        lambda: make_principal(tenant_id="tenant-b")
    )

    response = await http_client.get(
        f"/api/v1/internal/tasks/{accepted.task_id}",
        headers={"X-Request-ID": "document-query-denied"},
    )

    assert response.status_code == 403
    assert response.json()["code"] == "PERMISSION_DENIED"
    assert "tenant" not in response.text


@pytest.mark.anyio
async def test_get_missing_document_task_returns_not_found(
    http_client: httpx.AsyncClient,
) -> None:
    http_client._transport.app.state.document_service = make_service()

    response = await http_client.get(
        "/api/v1/internal/tasks/task-missing",
        headers={"X-Request-ID": "document-query-missing"},
    )

    assert response.status_code == 404
    assert response.json()["code"] == "RESOURCE_NOT_FOUND"


@pytest.mark.anyio
async def test_streaming_invalid_last_event_id_returns_not_found(
    http_client: httpx.AsyncClient,
) -> None:
    service = make_service(reader=StaticReader())
    http_client._transport.app.state.document_service = service
    accepted = await service.submit_ingestion(
        make_resource(),
        make_principal(),
        idempotency_key="http-invalid-last-event",
    )

    response = await http_client.get(
        f"/api/v1/internal/tasks/{accepted.task_id}/events",
        headers={"Last-Event-ID": "event-missing"},
    )

    assert response.status_code == 404
    assert response.json()["code"] == "RESOURCE_NOT_FOUND"


@pytest.mark.anyio
async def test_document_task_openapi_declares_contract(
    http_client: httpx.AsyncClient,
) -> None:
    response = await http_client.get("/openapi.json")
    schema = response.json()
    operation = schema["paths"][
        "/api/v1/internal/tasks/{taskId}"
    ]["get"]
    submit = schema["paths"][
        "/api/v1/internal/resources/{resourceId}/ingestion-tasks"
    ]["post"]

    assert "200" in operation["responses"]
    assert "4XX" in operation["responses"]
    assert operation["responses"]["200"]["headers"]["X-Request-ID"]
    assert "202" in submit["responses"]
    assert submit["responses"]["202"]["headers"]["X-Request-ID"]


@pytest.mark.anyio
async def test_document_task_events_stream_and_resume_from_event_id(
    http_client: httpx.AsyncClient,
) -> None:
    service = make_service(reader=StaticReader())
    http_client._transport.app.state.document_service = service
    accepted = await service.submit_ingestion(
        make_resource(),
        make_principal(),
        idempotency_key="http-sse",
    )
    await service.execute_ingestion(accepted.task_id)

    complete = await http_client.get(
        f"/api/v1/internal/tasks/{accepted.task_id}/events",
        headers={"X-Request-ID": "document-sse-1"},
    )
    assert complete.status_code == 200
    assert complete.headers["content-type"].startswith(
        "text/event-stream"
    )
    assert "event: TASK_CREATED" in complete.text
    assert "event: FINAL" in complete.text
    assert '"resultRef"' in complete.text

    created = await service.list_ingestion_events(
        accepted.task_id,
        principal=make_principal(),
    )
    resumed = await http_client.get(
        f"/api/v1/internal/tasks/{accepted.task_id}/events",
        headers={
            "X-Request-ID": "document-sse-2",
            "Last-Event-ID": created[0].event_id,
        },
    )
    assert resumed.status_code == 200
    assert "event: TASK_CREATED" not in resumed.text
    assert "event: FINAL" in resumed.text
