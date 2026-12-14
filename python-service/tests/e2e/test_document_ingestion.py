"""End-to-end Document ingestion through HTTP, Outbox, Worker, and SSE."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from app.api.dependencies import get_document_principal
from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ObjectRef, ParsedDocument, ResourceRef
from app.core.config import Settings
from app.main import create_app
from app.modules.knowledge_engine.document.access import DocumentAccessPolicy
from app.modules.knowledge_engine.document.outbox_dispatcher import (
    DocumentOutboxDispatcher,
)
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)
from app.modules.knowledge_engine.document.sqlalchemy_repository import (
    SqlAlchemyDocumentRepository,
    create_document_schema,
)
from app.modules.knowledge_engine.document.sqlalchemy_task_store import (
    SqlAlchemyDocumentTaskStore,
)
from app.workers.document_tasks import DocumentTaskWorker


CREATED_AT = datetime(2026, 12, 7, 16, 0, tzinfo=UTC)


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="teacher-e2e",
        roles=("teacher",),
        permissions=("resource:read", "resource:manage"),
        tenant_id="tenant-e2e",
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT + timedelta(hours=1),
        request_id="request-e2e",
        session_id=None,
    )


def make_resource() -> ResourceRef:
    return ResourceRef(
        resource_id="resource-e2e",
        resource_version="01",
        course_id="course-2026",
        chapter_id="chapter-trees",
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/e2e.md",
        ),
        file_name="e2e.md",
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

    async def ensure_can_manage_chunk_sets(
        self,
        principal: VerifiedUserContext,
        document: ParsedDocument,
    ) -> None:
        return None


class StaticReader:
    async def read(self, resource: ResourceRef) -> bytes:
        return (
            "# 树结构\n\n"
            "树是一种非线性数据结构。\n\n"
            "## 遍历\n\n"
            "前序遍历先访问根节点。"
        ).encode()


class StaticPrincipalResolver:
    async def resolve(self, task: object) -> VerifiedUserContext:
        return make_principal()


class WorkerPublisher:
    def __init__(self, worker: DocumentTaskWorker) -> None:
        self.worker = worker

    async def publish(
        self,
        task_id: str,
        payload: dict[str, object],
    ) -> None:
        await self.worker.run_once(task_id)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_document_ingestion_end_to_end(tmp_path: Path) -> None:
    path = tmp_path / "document-e2e.db"
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{path.as_posix()}"
    )
    await create_document_schema(engine)
    repository = SqlAlchemyDocumentRepository(engine)
    task_store = SqlAlchemyDocumentTaskStore(engine)
    policy = AllowPolicy()
    principal = make_principal()
    service = DocumentApplicationService(
        repository=repository,
        access_policy=policy,
        content_reader=StaticReader(),
        task_store=task_store,
        principal_resolver=StaticPrincipalResolver(),
        clock=lambda: CREATED_AT,
    )
    worker = DocumentTaskWorker(service)
    dispatcher = DocumentOutboxDispatcher(
        store=task_store,
        publisher=WorkerPublisher(worker),
        clock=lambda: CREATED_AT,
    )
    app = create_app(
        Settings(_env_file=None, app_env="test"),
        include_document_routes=True,
    )
    app.state.document_service = service
    app.dependency_overrides[get_document_principal] = make_principal

    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            created = await client.post(
                (
                    "/api/v1/internal/resources/"
                    "resource-e2e/ingestion-tasks"
                ),
                json=make_resource().model_dump(
                    mode="json",
                    by_alias=True,
                ),
                headers={
                    "X-Request-ID": "document-e2e-1",
                    "Idempotency-Key": "document-e2e-1",
                },
            )
            assert created.status_code == 202
            task_id = created.json()["data"]["taskId"]

            assert await dispatcher.dispatch_once() is True
            status = await client.get(
                f"/api/v1/internal/tasks/{task_id}",
                headers={"X-Request-ID": "document-e2e-2"},
            )
            assert status.status_code == 200
            task = status.json()["data"]
            assert task["status"] == "SUCCEEDED"
            assert task["progress"] == 100

            events = await client.get(
                f"/api/v1/internal/tasks/{task_id}/events",
                headers={"X-Request-ID": "document-e2e-3"},
            )
            assert events.status_code == 200
            assert "event: TASK_CREATED" in events.text
            assert "event: FINAL" in events.text

        document = await service.get_document(
            task["resultRef"],
            principal=principal,
        )
        chunk_sets = await service.list_chunk_sets(
            document.document_id,
            principal=principal,
        )
        assert len(chunk_sets) == 1
        assert chunk_sets[0].status == "READY"

        ready_chunks = await service.list_chunks(
            document.document_id,
            page=1,
            page_size=20,
            chunk_set_id=chunk_sets[0].chunk_set_id,
            principal=principal,
        )
        assert ready_chunks.total == len(ready_chunks.items)

        activated = await service.activate_chunk_set(
            document.document_id,
            chunk_sets[0].chunk_set_id,
            principal=principal,
        )
        assert activated.status == "ACTIVE"

        chunks = await service.list_chunks(
            document.document_id,
            page=1,
            page_size=20,
            principal=principal,
        )
        assert document.resource_id == "resource-e2e"
        assert document.resource_version == "01"
        assert document.sections[0]["title"] == "树结构"
        assert chunks.total == len(chunks.items)
        assert chunks.items[0].content
        assert (
            chunks.items[0].source_locator.paragraph_index is not None
        )
        assert chunk_sets[0].document_id == document.document_id
    finally:
        await engine.dispose()
