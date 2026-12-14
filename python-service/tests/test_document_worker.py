"""Tests for the Document ingestion worker boundary."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ObjectRef, ParsedDocument, ResourceRef
from app.core.exceptions import (
    AuthorizationError,
    ConflictError,
    DependencyUnavailableError,
)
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
from app.workers.document_tasks import DocumentTaskWorker


CREATED_AT = datetime(2026, 12, 7, 14, 0, tzinfo=UTC)


def make_resource() -> ResourceRef:
    return ResourceRef(
        resource_id="worker-resource",
        resource_version="01",
        course_id="course-2026",
        chapter_id="chapter-trees",
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/worker-source.md",
        ),
        file_name="worker-source.md",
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
        request_id="request-worker",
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
    async def resolve(self, task: object) -> VerifiedUserContext:
        return make_principal()


class FlakyReader:
    def __init__(self, *, fail_first: bool = True) -> None:
        self.calls = 0
        self.fail_first = fail_first

    async def read(self, resource: ResourceRef) -> bytes:
        self.calls += 1
        if self.fail_first and self.calls == 1:
            raise DependencyUnavailableError("temporary")
        return "# 恢复\n\n第二次读取成功。".encode()


class BlockingReader:
    def __init__(self) -> None:
        self.calls = 0
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def read(self, resource: ResourceRef) -> bytes:
        self.calls += 1
        self.started.set()
        await self.release.wait()
        return "# 并发\n\n只解析一次。".encode()


def make_worker(
    *,
    reader: FlakyReader | BlockingReader,
    policy: TogglePolicy | None = None,
) -> tuple[
    DocumentTaskWorker,
    DocumentApplicationService,
    InMemoryDocumentTaskStore,
    TogglePolicy,
]:
    active_policy = policy or TogglePolicy()
    store = InMemoryDocumentTaskStore()
    service = DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        access_policy=active_policy,
        content_reader=reader,
        task_store=store,
        principal_resolver=StaticPrincipalResolver(),
        clock=lambda: CREATED_AT,
    )
    return (
        DocumentTaskWorker(service),
        service,
        store,
        active_policy,
    )


def test_duplicate_worker_message_reuses_completed_result() -> None:
    reader = FlakyReader(fail_first=False)
    worker, service, store, _ = make_worker(reader=reader)

    async def scenario() -> None:
        accepted = await service.submit_ingestion(
            make_resource(),
            make_principal(),
            idempotency_key="worker-重复",
        )

        first = await worker.run_once(accepted.task_id)
        repeated = await worker.run_once(accepted.task_id)

        assert first.document_id == repeated.document_id
        assert reader.calls == 1
        assert (await store.get(accepted.task_id)).status == "SUCCEEDED"

    asyncio.run(scenario())


def test_worker_retries_transient_failure_on_redelivery() -> None:
    reader = FlakyReader()
    worker, service, store, _ = make_worker(reader=reader)

    async def scenario() -> None:
        accepted = await service.submit_ingestion(
            make_resource(),
            make_principal(),
            idempotency_key="worker-retry",
        )

        with pytest.raises(DependencyUnavailableError):
            await worker.run_once(accepted.task_id)
        retrying = await store.get(accepted.task_id)
        assert retrying.status == "QUEUED"
        assert retrying.attempt == 1
        assert retrying.current_stage == "retry_scheduled"

        document = await worker.run_once(accepted.task_id)
        finished = await store.get(accepted.task_id)
        assert document.status == "SUCCEEDED"
        assert finished.status == "SUCCEEDED"
        assert finished.attempt == 2
        assert reader.calls == 2

    asyncio.run(scenario())


def test_worker_does_not_retry_permanent_failure() -> None:
    reader = FlakyReader()
    policy = TogglePolicy()
    worker, service, store, _ = make_worker(reader=reader, policy=policy)

    async def scenario() -> None:
        accepted = await service.submit_ingestion(
            make_resource(),
            make_principal(),
            idempotency_key="worker-permanent",
        )
        policy.allow_ingest = False

        with pytest.raises(AuthorizationError):
            await worker.run_once(accepted.task_id)
        failed = await store.get(accepted.task_id)
        assert failed.status == "FAILED"
        assert failed.attempt == 1
        assert reader.calls == 0

        with pytest.raises(ConflictError):
            await worker.run_once(accepted.task_id)
        assert reader.calls == 0

    asyncio.run(scenario())


def test_concurrent_worker_messages_parse_only_once() -> None:
    reader = BlockingReader()
    worker, service, store, _ = make_worker(reader=reader)

    async def scenario() -> None:
        accepted = await service.submit_ingestion(
            make_resource(),
            make_principal(),
            idempotency_key="worker-concurrent",
        )
        first = asyncio.create_task(worker.run_once(accepted.task_id))
        await reader.started.wait()
        with pytest.raises(ConflictError):
            await worker.run_once(accepted.task_id)
        reader.release.set()
        document = await first

        assert document.status == "SUCCEEDED"
        assert reader.calls == 1
        assert (await store.get(accepted.task_id)).status == "SUCCEEDED"

    asyncio.run(scenario())


def test_active_worker_renews_lease_while_reading_long_document() -> None:
    reader = BlockingReader()
    store = InMemoryDocumentTaskStore()
    service = DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        access_policy=TogglePolicy(),
        content_reader=reader,
        task_store=store,
        principal_resolver=StaticPrincipalResolver(),
        task_lease_duration=timedelta(seconds=0.4),
    )
    worker = DocumentTaskWorker(service)

    async def scenario() -> None:
        accepted = await service.submit_ingestion(
            make_resource(),
            make_principal(),
            idempotency_key="worker-heartbeat",
        )
        first = asyncio.create_task(worker.run_once(accepted.task_id))
        await reader.started.wait()
        await asyncio.sleep(0.6)

        intruder = await store.claim_task(
            accepted.task_id,
            claim_token="intruder",
            claimed_at=datetime.now(UTC),
            lease_duration=timedelta(seconds=0.4),
        )
        reader.release.set()
        first_result = (await asyncio.gather(first, return_exceptions=True))[0]

        assert intruder is None
        assert not isinstance(first_result, Exception)
        assert first_result.status == "SUCCEEDED"
        assert reader.calls == 1

    asyncio.run(scenario())
