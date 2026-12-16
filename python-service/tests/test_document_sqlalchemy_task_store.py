"""Tests for durable Document ingestion tasks and outbox messages."""

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from app.contracts.common import PublicError
from app.contracts.resources import ObjectRef, ResourceRef
from app.contracts.tasks import AITask
from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.modules.knowledge_engine.document.sqlalchemy_repository import (
    create_document_schema,
)
from app.modules.knowledge_engine.document.sqlalchemy_task_store import (
    SqlAlchemyDocumentTaskStore,
)
from app.modules.knowledge_engine.document.outbox_dispatcher import (
    DocumentOutboxDispatcher,
)


CREATED_AT = datetime(2026, 12, 7, 13, 30, tzinfo=UTC)


class RecordingPublisher:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[tuple[str, dict[str, object]]] = []

    async def publish(
        self,
        task_id: str,
        payload: dict[str, object],
    ) -> None:
        if self.fail:
            raise RuntimeError("publisher failed")
        self.calls.append((task_id, payload))


def database_url(path: Path) -> str:
    return f"sqlite+aiosqlite:///{path.as_posix()}"


def make_resource() -> ResourceRef:
    return ResourceRef(
        resource_id="resource-task-store",
        resource_version="03",
        course_id="course-2026",
        chapter_id=None,
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/task-store.md",
        ),
        file_name="task-store.md",
        mime_type="text/markdown",
    )


def make_task(
    *,
    task_id: str = "task-1",
    idempotency_key: str = "ingest-1",
) -> AITask:
    return AITask(
        task_id=task_id,
        task_type="DOCUMENT_INGESTION",
        status="QUEUED",
        owner_user_id="teacher-1",
        tenant_id="tenant-a",
        resource_ref=make_resource(),
        idempotency_key=idempotency_key,
        attempt=0,
        max_attempts=3,
        progress=0,
        current_stage="queued",
        result_ref=None,
        error=None,
        created_at=CREATED_AT,
        updated_at=CREATED_AT,
        started_at=None,
        finished_at=None,
    )


def test_task_and_outbox_survive_engine_restart(tmp_path: Path) -> None:
    path = tmp_path / "tasks.db"

    async def scenario() -> None:
        first_engine = create_async_engine(database_url(path))
        await create_document_schema(first_engine)
        first_store = SqlAlchemyDocumentTaskStore(first_engine)
        created = await first_store.create(make_task())
        outbox = await first_store.list_pending_outbox()
        assert created.status == "QUEUED"
        assert len(outbox) == 1
        await first_engine.dispose()

        second_engine = create_async_engine(database_url(path))
        second_store = SqlAlchemyDocumentTaskStore(second_engine)
        loaded = await second_store.get("task-1")
        assert loaded == make_task()
        assert len(await second_store.list_pending_outbox()) == 1
        await second_engine.dispose()

    asyncio.run(scenario())


def test_task_events_are_durable_and_completion_is_terminal(
    tmp_path: Path,
) -> None:
    path = tmp_path / "events.db"

    async def scenario() -> None:
        first_engine = create_async_engine(database_url(path))
        await create_document_schema(first_engine)
        first_store = SqlAlchemyDocumentTaskStore(first_engine)
        await first_store.create(make_task())
        created_events = await first_store.list_events("task-1")
        assert [(event.event_type, event.sequence) for event in created_events] == [
            ("TASK_CREATED", 0)
        ]

        await first_store.claim_task(
            "task-1",
            claim_token="worker-a",
            claimed_at=CREATED_AT,
            lease_duration=timedelta(seconds=30),
        )
        await first_store.complete_task(
            "task-1",
            claim_token="worker-a",
            result_ref="document-1",
            completed_at=CREATED_AT + timedelta(seconds=5),
        )
        await first_engine.dispose()

        second_engine = create_async_engine(database_url(path))
        second_store = SqlAlchemyDocumentTaskStore(second_engine)
        events = await second_store.list_events(
            "task-1",
            after_event_id=created_events[0].event_id,
        )
        assert [(event.event_type, event.sequence) for event in events] == [
            ("FINAL", 1)
        ]
        final = events[0]
        assert final.progress == 100
        assert final.stage == "completed"
        assert final.payload.model_dump(mode="json") == {
            "resultRef": "document-1"
        }
        await second_engine.dispose()

    asyncio.run(scenario())


def test_idempotency_is_unique_and_reusable(tmp_path: Path) -> None:
    path = tmp_path / "idempotency.db"

    async def scenario() -> None:
        engine = create_async_engine(database_url(path))
        await create_document_schema(engine)
        store = SqlAlchemyDocumentTaskStore(engine)
        await store.create(make_task())

        found = await store.find_idempotent(
            tenant_id="tenant-a",
            owner_user_id="teacher-1",
            idempotency_key="ingest-1",
        )
        assert found is not None
        assert found.task_id == "task-1"

        with pytest.raises(ConflictError):
            await store.create(
                make_task(
                    task_id="task-2",
                    idempotency_key="ingest-1",
                )
            )
        await engine.dispose()

    asyncio.run(scenario())


def test_task_update_and_outbox_publish_are_durable(tmp_path: Path) -> None:
    path = tmp_path / "updates.db"

    async def scenario() -> None:
        engine = create_async_engine(database_url(path))
        await create_document_schema(engine)
        store = SqlAlchemyDocumentTaskStore(engine)
        task = await store.create(make_task())
        started_at = CREATED_AT.replace(minute=31)
        running = await store.update(
            task.model_copy(
                update={
                    "status": "RUNNING",
                    "attempt": 1,
                    "current_stage": "authorizing",
                    "started_at": started_at,
                    "updated_at": started_at,
                }
            )
        )
        assert running.status == "RUNNING"

        outbox = await store.claim_outbox(
            claim_token="claim-update",
            claimed_at=started_at,
            lease_duration=timedelta(seconds=30),
        )
        assert outbox is not None
        await store.mark_outbox_published(
            outbox.outbox_id,
            claim_token="claim-update",
            published_at=started_at,
        )
        assert await store.list_pending_outbox() == []
        await engine.dispose()

    asyncio.run(scenario())


def test_missing_task_is_not_found(tmp_path: Path) -> None:
    path = tmp_path / "missing.db"

    async def scenario() -> None:
        engine = create_async_engine(database_url(path))
        await create_document_schema(engine)
        store = SqlAlchemyDocumentTaskStore(engine)
        with pytest.raises(ResourceNotFoundError):
            await store.get("task-missing")
        await engine.dispose()

    asyncio.run(scenario())


def test_outbox_claim_is_exclusive_until_lease_expires(
    tmp_path: Path,
) -> None:
    path = tmp_path / "lease.db"

    async def scenario() -> None:
        engine = create_async_engine(database_url(path))
        await create_document_schema(engine)
        store = SqlAlchemyDocumentTaskStore(engine)
        await store.create(make_task())

        first = await store.claim_outbox(
            claim_token="worker-a",
            claimed_at=CREATED_AT,
            lease_duration=timedelta(seconds=30),
        )
        duplicate = await store.claim_outbox(
            claim_token="worker-b",
            claimed_at=CREATED_AT + timedelta(seconds=10),
            lease_duration=timedelta(seconds=30),
        )
        recovered = await store.claim_outbox(
            claim_token="worker-b",
            claimed_at=CREATED_AT + timedelta(seconds=31),
            lease_duration=timedelta(seconds=30),
        )

        assert first is not None
        assert first.claim_token == "worker-a"
        assert first.attempts == 1
        assert duplicate is None
        assert recovered is not None
        assert recovered.claim_token == "worker-b"
        assert recovered.attempts == 2
        await engine.dispose()

    asyncio.run(scenario())


def test_task_claim_is_exclusive_until_lease_expires(
    tmp_path: Path,
) -> None:
    path = tmp_path / "task-lease.db"

    async def scenario() -> None:
        engine = create_async_engine(database_url(path))
        await create_document_schema(engine)
        store = SqlAlchemyDocumentTaskStore(engine)
        await store.create(make_task())

        first = await store.claim_task(
            "task-1",
            claim_token="worker-a",
            claimed_at=CREATED_AT,
            lease_duration=timedelta(seconds=30),
        )
        duplicate = await store.claim_task(
            "task-1",
            claim_token="worker-b",
            claimed_at=CREATED_AT + timedelta(seconds=10),
            lease_duration=timedelta(seconds=30),
        )
        renewed = await store.renew_task_claim(
            "task-1",
            claim_token="worker-a",
            renewed_at=CREATED_AT + timedelta(seconds=20),
            lease_duration=timedelta(seconds=30),
        )
        still_running = await store.claim_task(
            "task-1",
            claim_token="worker-b",
            claimed_at=CREATED_AT + timedelta(seconds=40),
            lease_duration=timedelta(seconds=30),
        )
        recovered = await store.claim_task(
            "task-1",
            claim_token="worker-b",
            claimed_at=CREATED_AT + timedelta(seconds=51),
            lease_duration=timedelta(seconds=30),
        )

        assert first is not None
        assert first.status == "RUNNING"
        assert first.attempt == 1
        assert duplicate is None
        assert renewed is True
        assert still_running is None
        assert recovered is not None
        assert recovered.status == "RUNNING"
        assert recovered.attempt == 2
        assert await store.renew_task_claim(
            "task-1",
            claim_token="worker-a",
            renewed_at=CREATED_AT + timedelta(seconds=52),
            lease_duration=timedelta(seconds=30),
        ) is False
        assert (await store.get("task-1")).attempt == 2
        await engine.dispose()

    asyncio.run(scenario())


def test_successful_task_completion_cannot_be_reclaimed(
    tmp_path: Path,
) -> None:
    path = tmp_path / "task-success.db"

    async def scenario() -> None:
        engine = create_async_engine(database_url(path))
        await create_document_schema(engine)
        store = SqlAlchemyDocumentTaskStore(engine)
        await store.create(make_task())
        await store.claim_task(
            "task-1",
            claim_token="worker-a",
            claimed_at=CREATED_AT,
            lease_duration=timedelta(seconds=30),
        )

        completed = await store.complete_task(
            "task-1",
            claim_token="worker-a",
            result_ref="document-1",
            completed_at=CREATED_AT + timedelta(seconds=5),
        )
        reclaimed = await store.claim_task(
            "task-1",
            claim_token="worker-b",
            claimed_at=CREATED_AT + timedelta(seconds=31),
            lease_duration=timedelta(seconds=30),
        )

        assert completed.status == "SUCCEEDED"
        assert completed.result_ref == "document-1"
        assert completed.progress == 100
        assert completed.finished_at == CREATED_AT + timedelta(seconds=5)
        assert reclaimed is None
        await engine.dispose()

    asyncio.run(scenario())


def test_retryable_task_failure_requeues_until_attempts_are_exhausted(
    tmp_path: Path,
) -> None:
    path = tmp_path / "task-retry.db"
    error = PublicError(
        code="DEPENDENCY_UNAVAILABLE",
        message="Dependency unavailable",
    )

    async def scenario() -> None:
        engine = create_async_engine(database_url(path))
        await create_document_schema(engine)
        store = SqlAlchemyDocumentTaskStore(engine)
        await store.create(make_task())

        for attempt in range(1, 4):
            claimed = await store.claim_task(
                "task-1",
                claim_token=f"worker-{attempt}",
                claimed_at=CREATED_AT + timedelta(seconds=attempt * 10),
                lease_duration=timedelta(seconds=30),
            )
            assert claimed is not None
            failed = await store.fail_task(
                "task-1",
                claim_token=f"worker-{attempt}",
                error=error,
                retryable=True,
                failed_at=CREATED_AT + timedelta(
                    seconds=attempt * 10 + 1
                ),
            )
            assert failed.attempt == attempt
            assert failed.status == (
                "QUEUED" if attempt < 3 else "FAILED"
            )

        assert await store.claim_task(
            "task-1",
            claim_token="worker-after-exhaustion",
            claimed_at=CREATED_AT + timedelta(seconds=100),
            lease_duration=timedelta(seconds=30),
        ) is None
        events = await store.list_events("task-1")
        assert [
            (event.event_type, event.sequence)
            for event in events
        ] == [
            ("TASK_CREATED", 0),
            ("PROGRESS", 1),
            ("PROGRESS", 2),
            ("ERROR", 3),
        ]
        await engine.dispose()

    asyncio.run(scenario())


def test_expired_worker_cannot_overwrite_newer_task_claim(
    tmp_path: Path,
) -> None:
    path = tmp_path / "task-stale-claim.db"

    async def scenario() -> None:
        engine = create_async_engine(database_url(path))
        await create_document_schema(engine)
        store = SqlAlchemyDocumentTaskStore(engine)
        await store.create(make_task())
        await store.claim_task(
            "task-1",
            claim_token="worker-a",
            claimed_at=CREATED_AT,
            lease_duration=timedelta(seconds=30),
        )
        replacement = await store.claim_task(
            "task-1",
            claim_token="worker-b",
            claimed_at=CREATED_AT + timedelta(seconds=31),
            lease_duration=timedelta(seconds=30),
        )
        assert replacement is not None

        with pytest.raises(ConflictError):
            await store.complete_task(
                "task-1",
                claim_token="worker-a",
                result_ref="stale-result",
                completed_at=CREATED_AT + timedelta(seconds=32),
            )

        current = await store.get("task-1")
        assert current.status == "RUNNING"
        assert current.attempt == 2
        assert current.result_ref is None
        await engine.dispose()

    asyncio.run(scenario())


def test_claimed_task_recovers_after_worker_restart(
    tmp_path: Path,
) -> None:
    path = tmp_path / "task-claim-restart.db"

    async def scenario() -> None:
        first_engine = create_async_engine(database_url(path))
        await create_document_schema(first_engine)
        first_store = SqlAlchemyDocumentTaskStore(first_engine)
        await first_store.create(make_task())
        await first_store.claim_task(
            "task-1",
            claim_token="dead-worker",
            claimed_at=CREATED_AT,
            lease_duration=timedelta(seconds=30),
        )
        await first_engine.dispose()

        second_engine = create_async_engine(database_url(path))
        second_store = SqlAlchemyDocumentTaskStore(second_engine)
        recovered = await second_store.claim_task(
            "task-1",
            claim_token="new-worker",
            claimed_at=CREATED_AT + timedelta(seconds=31),
            lease_duration=timedelta(seconds=30),
        )
        assert recovered is not None
        assert recovered.status == "RUNNING"
        assert recovered.attempt == 2
        await second_engine.dispose()

    asyncio.run(scenario())


def test_dispatcher_publishes_task_and_marks_outbox(
    tmp_path: Path,
) -> None:
    path = tmp_path / "dispatch.db"

    async def scenario() -> None:
        engine = create_async_engine(database_url(path))
        await create_document_schema(engine)
        store = SqlAlchemyDocumentTaskStore(engine)
        await store.create(make_task())
        publisher = RecordingPublisher()
        dispatcher = DocumentOutboxDispatcher(
            store=store,
            publisher=publisher,
            clock=lambda: CREATED_AT + timedelta(seconds=5),
            token_factory=lambda: "claim-success",
            lease_duration=timedelta(seconds=30),
        )

        assert await dispatcher.dispatch_once() is True
        assert publisher.calls == [
            (
                "task-1",
                {
                    "taskId": "task-1",
                    "taskType": "DOCUMENT_INGESTION",
                    "tenantId": "tenant-a",
                    "idempotencyKey": "ingest-1",
                },
            )
        ]
        assert await store.list_pending_outbox() == []
        await engine.dispose()

    asyncio.run(scenario())


def test_dispatcher_releases_failed_delivery_for_retry(
    tmp_path: Path,
) -> None:
    path = tmp_path / "dispatch-failure.db"

    async def scenario() -> None:
        engine = create_async_engine(database_url(path))
        await create_document_schema(engine)
        store = SqlAlchemyDocumentTaskStore(engine)
        await store.create(make_task())
        dispatcher = DocumentOutboxDispatcher(
            store=store,
            publisher=RecordingPublisher(fail=True),
            clock=lambda: CREATED_AT + timedelta(seconds=5),
            token_factory=lambda: "claim-failure",
            lease_duration=timedelta(seconds=30),
        )

        assert await dispatcher.dispatch_once() is False
        pending = await store.list_pending_outbox()
        assert len(pending) == 1
        assert pending[0].attempts == 1
        assert pending[0].last_error == "publisher failed"
        await engine.dispose()

    asyncio.run(scenario())


def test_claimed_outbox_recovers_after_restart(tmp_path: Path) -> None:
    path = tmp_path / "lease-restart.db"

    async def scenario() -> None:
        first_engine = create_async_engine(database_url(path))
        await create_document_schema(first_engine)
        first_store = SqlAlchemyDocumentTaskStore(first_engine)
        await first_store.create(make_task())
        await first_store.claim_outbox(
            claim_token="dead-worker",
            claimed_at=CREATED_AT,
            lease_duration=timedelta(seconds=30),
        )
        await first_engine.dispose()

        second_engine = create_async_engine(database_url(path))
        second_store = SqlAlchemyDocumentTaskStore(second_engine)
        recovered = await second_store.claim_outbox(
            claim_token="new-worker",
            claimed_at=CREATED_AT + timedelta(seconds=31),
            lease_duration=timedelta(seconds=30),
        )
        assert recovered is not None
        assert recovered.claim_token == "new-worker"
        await second_engine.dispose()

    asyncio.run(scenario())
