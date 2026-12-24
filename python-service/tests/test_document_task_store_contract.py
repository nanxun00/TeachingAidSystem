"""Contract tests shared by Document task-store implementations."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.contracts.common import PublicError
from app.contracts.resources import ObjectRef, ResourceRef
from app.contracts.tasks import AITask
from app.core.exceptions import ConflictError
from app.modules.knowledge_engine.document.task import (
    InMemoryDocumentTaskStore,
)


CREATED_AT = datetime(2026, 12, 8, 20, 0, tzinfo=UTC)


def make_resource() -> ResourceRef:
    return ResourceRef(
        resource_id="resource-task-contract",
        resource_version="01",
        course_id="course-2026",
        chapter_id=None,
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/task-contract.md",
        ),
        file_name="task-contract.md",
        mime_type="text/markdown",
    )


def make_task(
    *,
    task_id: str = "task-contract",
    idempotency_key: str = "idempotency-contract",
    tenant_id: str | None = "tenant-contract",
) -> AITask:
    return AITask(
        task_id=task_id,
        task_type="DOCUMENT_INGESTION",
        status="QUEUED",
        owner_user_id="owner-contract",
        tenant_id=tenant_id,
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


def test_inmemory_store_requires_tenant_and_unique_idempotency() -> None:
    async def scenario() -> None:
        store = InMemoryDocumentTaskStore()
        with pytest.raises(ValueError, match="tenant"):
            await store.create(make_task(tenant_id=None))

        await store.create(make_task())
        with pytest.raises(ConflictError):
            await store.create(make_task(task_id="task-other"))

    asyncio.run(scenario())


def test_inmemory_claim_and_renew_validate_inputs() -> None:
    async def scenario() -> None:
        store = InMemoryDocumentTaskStore()
        await store.create(make_task())
        with pytest.raises(ValueError, match="claim_token"):
            await store.claim_task(
                "task-contract",
                claim_token=" ",
                claimed_at=CREATED_AT,
                lease_duration=timedelta(seconds=30),
            )
        with pytest.raises(ValueError, match="lease_duration"):
            await store.claim_task(
                "task-contract",
                claim_token="worker-a",
                claimed_at=CREATED_AT,
                lease_duration=timedelta(0),
            )
        with pytest.raises(ValueError, match="claim_token"):
            await store.renew_task_claim(
                "task-contract",
                claim_token="",
                renewed_at=CREATED_AT,
                lease_duration=timedelta(seconds=30),
            )
        with pytest.raises(ValueError, match="lease_duration"):
            await store.renew_task_claim(
                "task-contract",
                claim_token="worker-a",
                renewed_at=CREATED_AT,
                lease_duration=timedelta(0),
            )

    asyncio.run(scenario())


def test_inmemory_complete_and_fail_validate_inputs() -> None:
    async def scenario() -> None:
        store = InMemoryDocumentTaskStore()
        await store.create(make_task())
        await store.claim_task(
            "task-contract",
            claim_token="worker-a",
            claimed_at=CREATED_AT,
            lease_duration=timedelta(seconds=30),
        )
        with pytest.raises(ValueError, match="result_ref"):
            await store.complete_task(
                "task-contract",
                claim_token="worker-a",
                result_ref=" ",
                completed_at=CREATED_AT,
            )
        with pytest.raises(ValueError, match="claim_token"):
            await store.fail_task(
                "task-contract",
                claim_token="",
                error=PublicError(
                    code="DEPENDENCY_UNAVAILABLE",
                    message="Dependency unavailable",
                ),
                retryable=True,
                failed_at=CREATED_AT,
            )

    asyncio.run(scenario())
