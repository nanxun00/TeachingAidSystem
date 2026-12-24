"""Tests for public Document ingestion task submission and execution."""

import asyncio
import copy
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ObjectRef, ParsedDocument, ResourceRef
from app.core.exceptions import (
    AuthorizationError,
    ConflictError,
    ResourceNotFoundError,
)
from app.modules.knowledge_engine.document.access import DocumentAccessPolicy
from app.modules.knowledge_engine.document.repository import (
    InMemoryDocumentRepository,
)
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)
from app.modules.knowledge_engine.document.sqlalchemy_repository import (
    create_document_schema,
)
from app.modules.knowledge_engine.document.sqlalchemy_task_store import (
    SqlAlchemyDocumentTaskStore,
)
from app.modules.knowledge_engine.document.task import (
    InMemoryDocumentTaskStore,
)


CREATED_AT = datetime(2026, 12, 7, 13, 0, tzinfo=UTC)


def make_resource(
    *,
    resource_id: str = "resource-task",
    version: str | int = "03",
) -> ResourceRef:
    return ResourceRef(
        resource_id=resource_id,
        resource_version=version,
        course_id="course-2026",
        chapter_id="chapter-trees",
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key=f"course-2026/{resource_id}.md",
        ),
        file_name=f"{resource_id}.md",
        mime_type="text/markdown",
    )


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="teacher-1",
        roles=("teacher",),
        permissions=("resource:read",),
        tenant_id="tenant-a",
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT.replace(year=2027),
        request_id="request-task",
        session_id=None,
    )


class TogglePolicy(DocumentAccessPolicy):
    def __init__(self) -> None:
        self.allow_ingest = True

    async def ensure_can_ingest(
        self,
        principal: VerifiedUserContext,
        resource: ResourceRef,
    ) -> None:
        if not self.allow_ingest:
            raise AuthorizationError("ingestion denied")

    async def ensure_can_read(
        self,
        principal: VerifiedUserContext,
        document: ParsedDocument,
    ) -> None:
        return None


class StaticPrincipalResolver:
    def __init__(self, principal: VerifiedUserContext) -> None:
        self.principal = principal

    async def resolve(self, task: object) -> VerifiedUserContext:
        return self.principal


class CountingReader:
    def __init__(self, content: bytes) -> None:
        self.content = content
        self.calls = 0

    async def read(self, resource: ResourceRef) -> bytes:
        self.calls += 1
        return self.content


class StaticClock:
    def __init__(self) -> None:
        self.value = CREATED_AT

    def __call__(self) -> datetime:
        current = self.value
        self.value = self.value.replace(second=self.value.second + 1)
        return current


def make_service(
    *,
    policy: TogglePolicy | None = None,
    reader: CountingReader | None = None,
    store: InMemoryDocumentTaskStore | None = None,
    resolver: StaticPrincipalResolver | None = None,
) -> tuple[
    DocumentApplicationService,
    InMemoryDocumentTaskStore,
    CountingReader,
    TogglePolicy,
]:
    active_policy = policy or TogglePolicy()
    active_reader = reader or CountingReader(
        "# 树\n\n任务执行后的正文。".encode()
    )
    active_store = store or InMemoryDocumentTaskStore()
    service = DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        access_policy=active_policy,
        content_reader=active_reader,
        task_store=active_store,
        principal_resolver=(
            resolver or StaticPrincipalResolver(make_principal())
        ),
        clock=StaticClock(),
    )
    return service, active_store, active_reader, active_policy


def test_submit_and_execute_document_ingestion_task() -> None:
    service, store, reader, _ = make_service()
    resource = make_resource()
    principal = make_principal()

    accepted = asyncio.run(
        service.submit_ingestion(
            resource,
            principal,
            idempotency_key="ingest-1",
        )
    )
    task = asyncio.run(store.get(accepted.task_id))

    assert accepted.status == "QUEUED"
    assert accepted.status_url.endswith(accepted.task_id)
    assert task.task_type == "DOCUMENT_INGESTION"
    assert task.resource_ref == resource
    assert task.tenant_id == "tenant-a"
    assert task.owner_user_id == "teacher-1"

    document = asyncio.run(service.execute_ingestion(accepted.task_id))
    finished = asyncio.run(store.get(accepted.task_id))

    assert document.status == "SUCCEEDED"
    assert reader.calls == 1
    assert finished.status == "SUCCEEDED"
    assert finished.result_ref == document.document_id
    assert finished.progress == 100
    assert finished.started_at is not None
    assert finished.finished_at is not None


def test_same_idempotency_key_reuses_task_and_conflicts_on_change() -> None:
    service, _, _, _ = make_service()
    principal = make_principal()
    resource = make_resource()

    first = asyncio.run(
        service.submit_ingestion(
            resource,
            principal,
            idempotency_key="ingest-same",
        )
    )
    repeated = asyncio.run(
        service.submit_ingestion(
            copy.deepcopy(resource),
            principal,
            idempotency_key="ingest-same",
        )
    )

    assert repeated.task_id == first.task_id
    with pytest.raises(ConflictError):
        asyncio.run(
            service.submit_ingestion(
                make_resource(resource_id="resource-other"),
                principal,
                idempotency_key="ingest-same",
            )
        )


def test_concurrent_same_idempotency_key_reuses_one_task(
    tmp_path: Path,
) -> None:
    path = tmp_path / "concurrent-idempotency.db"
    database_url = f"sqlite+aiosqlite:///{path.as_posix()}"
    resource = make_resource()
    principal = make_principal()

    async def scenario() -> None:
        engine = create_async_engine(database_url)
        await create_document_schema(engine)
        service = DocumentApplicationService(
            repository=InMemoryDocumentRepository(),
            access_policy=TogglePolicy(),
            content_reader=CountingReader(b"# concurrent"),
            task_store=SqlAlchemyDocumentTaskStore(engine),
            principal_resolver=StaticPrincipalResolver(principal),
            clock=lambda: CREATED_AT,
        )
        try:
            first, second = await asyncio.gather(
                service.submit_ingestion(
                    resource,
                    principal,
                    idempotency_key="ingest-concurrent",
                ),
                service.submit_ingestion(
                    resource,
                    principal,
                    idempotency_key="ingest-concurrent",
                ),
            )
            assert first.task_id == second.task_id
        finally:
            await engine.dispose()

    asyncio.run(scenario())


def test_repeated_execution_does_not_reparse_completed_task() -> None:
    service, _, reader, _ = make_service()
    accepted = asyncio.run(
        service.submit_ingestion(
            make_resource(),
            make_principal(),
            idempotency_key="ingest-repeat",
        )
    )

    first = asyncio.run(service.execute_ingestion(accepted.task_id))
    repeated = asyncio.run(service.execute_ingestion(accepted.task_id))

    assert repeated.document_id == first.document_id
    assert reader.calls == 1


def test_repeated_execution_rechecks_authorization_after_completion() -> None:
    policy = TogglePolicy()
    service, _, reader, _ = make_service(policy=policy)
    principal = make_principal()

    async def scenario() -> None:
        accepted = await service.submit_ingestion(
            make_resource(),
            principal,
            idempotency_key="ingest-revoke-after-complete",
        )
        await service.execute_ingestion(accepted.task_id)
        policy.allow_ingest = False

        with pytest.raises(AuthorizationError):
            await service.execute_ingestion(accepted.task_id)
        assert reader.calls == 1

    asyncio.run(scenario())


def test_execute_rechecks_current_authorization() -> None:
    policy = TogglePolicy()
    service, store, _, _ = make_service(policy=policy)
    accepted = asyncio.run(
        service.submit_ingestion(
            make_resource(),
            make_principal(),
            idempotency_key="ingest-revoked",
        )
    )
    policy.allow_ingest = False

    with pytest.raises(AuthorizationError):
        asyncio.run(service.execute_ingestion(accepted.task_id))
    task = asyncio.run(store.get(accepted.task_id))
    assert task.status == "FAILED"
    assert task.error is not None
    assert task.error.code == "PERMISSION_DENIED"


def test_execute_rejects_principal_from_another_tenant() -> None:
    other_principal = make_principal().model_copy(
        update={"tenant_id": "tenant-b"}
    )
    service, store, reader, _ = make_service(
        resolver=StaticPrincipalResolver(other_principal),
    )
    accepted = asyncio.run(
        service.submit_ingestion(
            make_resource(),
            make_principal(),
            idempotency_key="ingest-tenant-mismatch",
        )
    )

    with pytest.raises(AuthorizationError):
        asyncio.run(service.execute_ingestion(accepted.task_id))
    assert reader.calls == 0
    task = asyncio.run(store.get(accepted.task_id))
    assert task.status == "FAILED"


def test_missing_task_is_explicit() -> None:
    service, _, _, _ = make_service()

    with pytest.raises(ResourceNotFoundError):
        asyncio.run(service.execute_ingestion("task-missing"))


def test_execute_ingestion_recovers_expired_running_task_claim(
    tmp_path: Path,
) -> None:
    path = tmp_path / "expired-service-claim.db"
    database_url = f"sqlite+aiosqlite:///{path.as_posix()}"

    async def scenario() -> None:
        engine = create_async_engine(database_url)
        await create_document_schema(engine)
        store = SqlAlchemyDocumentTaskStore(engine)
        reader = CountingReader("# recovered\n\n租约过期后继续解析。".encode())
        now = [CREATED_AT]
        service = DocumentApplicationService(
            repository=InMemoryDocumentRepository(),
            access_policy=TogglePolicy(),
            content_reader=reader,
            task_store=store,
            principal_resolver=StaticPrincipalResolver(make_principal()),
            clock=lambda: now[0],
        )
        try:
            accepted = await service.submit_ingestion(
                make_resource(),
                make_principal(),
                idempotency_key="expired-claim",
            )
            await store.claim_task(
                accepted.task_id,
                claim_token="dead-worker",
                claimed_at=CREATED_AT,
                lease_duration=timedelta(seconds=1),
            )
            now[0] = CREATED_AT + timedelta(seconds=2)

            document = await service.execute_ingestion(accepted.task_id)
            finished = await store.get(accepted.task_id)

            assert document.status == "SUCCEEDED"
            assert reader.calls == 1
            assert finished.status == "SUCCEEDED"
            assert finished.attempt == 2
        finally:
            await engine.dispose()

    asyncio.run(scenario())


def test_get_ingestion_task_is_scoped_to_the_verified_owner() -> None:
    service, _, _, _ = make_service()
    principal = make_principal()

    async def scenario() -> None:
        accepted = await service.submit_ingestion(
            make_resource(),
            principal,
            idempotency_key="query-owned-task",
        )
        task = await service.get_ingestion_task(
            accepted.task_id,
            principal=principal,
        )
        assert task.task_id == accepted.task_id
        assert task.status == "QUEUED"

        other_tenant = principal.model_copy(update={"tenant_id": "tenant-b"})
        with pytest.raises(AuthorizationError):
            await service.get_ingestion_task(
                accepted.task_id,
                principal=other_tenant,
            )

        other_owner = principal.model_copy(update={"user_id": "teacher-2"})
        with pytest.raises(AuthorizationError):
            await service.get_ingestion_task(
                accepted.task_id,
                principal=other_owner,
            )

    asyncio.run(scenario())


def test_list_ingestion_events_replays_terminal_event_after_owner_auth() -> None:
    service, _, _, _ = make_service()
    principal = make_principal()

    async def scenario() -> None:
        accepted = await service.submit_ingestion(
            make_resource(),
            principal,
            idempotency_key="query-task-events",
        )
        created = await service.list_ingestion_events(
            accepted.task_id,
            principal=principal,
        )
        assert [event.event_type for event in created] == ["TASK_CREATED"]

        await service.execute_ingestion(accepted.task_id)
        replay = await service.list_ingestion_events(
            accepted.task_id,
            principal=principal,
            after_event_id=created[0].event_id,
        )
        assert [event.event_type for event in replay] == ["FINAL"]
        assert replay[0].sequence == 1

        with pytest.raises(AuthorizationError):
            await service.list_ingestion_events(
                accepted.task_id,
                principal=principal.model_copy(
                    update={"tenant_id": "tenant-b"}
                ),
            )

    asyncio.run(scenario())
