"""Durable Document ingestion task and outbox storage."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import (
    Column,
    DateTime,
    Index,
    Integer,
    JSON,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine

from app.contracts.common import PublicError
from app.contracts.resources import ResourceRef
from app.contracts.tasks import (
    AITask,
    EmptyPayload,
    FinalPayload,
    TaskEvent,
)
from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.modules.knowledge_engine.document.sqlalchemy_repository import (
    metadata,
)


JSON_TYPE = JSON().with_variant(JSONB, "postgresql")

ingestion_tasks = Table(
    "document_ingestion_tasks",
    metadata,
    Column("task_id", String(128), primary_key=True),
    Column("task_type", String(64), nullable=False),
    Column("status", String(32), nullable=False),
    Column("owner_user_id", String(128), nullable=False),
    Column("tenant_id", String(128), nullable=False),
    Column("resource_ref_json", JSON_TYPE, nullable=False),
    Column("idempotency_key", Text, nullable=False),
    Column("attempt", Integer, nullable=False),
    Column("max_attempts", Integer, nullable=False),
    Column("progress", Integer, nullable=True),
    Column("current_stage", String(128), nullable=True),
    Column("result_ref", String(128), nullable=True),
    Column("error_json", JSON_TYPE, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=True),
    Column("finished_at", DateTime(timezone=True), nullable=True),
    Column("claim_token", String(128), nullable=True),
    Column("claimed_at", DateTime(timezone=True), nullable=True),
    Column("lease_expires_at", DateTime(timezone=True), nullable=True),
    UniqueConstraint(
        "tenant_id",
        "owner_user_id",
        "idempotency_key",
        name="uq_document_task_idempotency",
    ),
)
Index(
    "ix_document_tasks_status",
    ingestion_tasks.c.status,
    ingestion_tasks.c.updated_at,
)

document_task_events = Table(
    "document_task_events",
    metadata,
    Column("event_id", String(128), primary_key=True),
    Column("task_id", String(128), nullable=False),
    Column("event_type", String(32), nullable=False),
    Column("sequence", Integer, nullable=False),
    Column("occurred_at", DateTime(timezone=True), nullable=False),
    Column("stage", String(128), nullable=True),
    Column("progress", Integer, nullable=True),
    Column("message", Text, nullable=True),
    Column("payload_json", JSON_TYPE, nullable=False),
    UniqueConstraint(
        "task_id",
        "sequence",
        name="uq_document_task_event_sequence",
    ),
)
Index(
    "ix_document_task_events_task_sequence",
    document_task_events.c.task_id,
    document_task_events.c.sequence,
)

document_task_outbox = Table(
    "document_task_outbox",
    metadata,
    Column("outbox_id", String(128), primary_key=True),
    Column("task_id", String(128), nullable=False),
    Column("event_type", String(64), nullable=False),
    Column("payload_json", JSON_TYPE, nullable=False),
    Column("attempts", Integer, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("claim_token", String(128), nullable=True),
    Column("claimed_at", DateTime(timezone=True), nullable=True),
    Column("lease_expires_at", DateTime(timezone=True), nullable=True),
    Column("last_error", Text, nullable=True),
    Column("published_at", DateTime(timezone=True), nullable=True),
    UniqueConstraint(
        "task_id",
        "event_type",
        name="uq_document_task_outbox_event",
    ),
)
Index(
    "ix_document_task_outbox_pending",
    document_task_outbox.c.published_at,
    document_task_outbox.c.created_at,
)


@dataclass(frozen=True, slots=True)
class DocumentTaskOutboxMessage:
    outbox_id: str
    task_id: str
    event_type: str
    payload: dict[str, object]
    attempts: int
    created_at: datetime
    claim_token: str | None = None
    claimed_at: datetime | None = None
    lease_expires_at: datetime | None = None
    last_error: str | None = None


class SqlAlchemyDocumentTaskStore:
    """Task store that writes the task and its creation event atomically."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def create(self, task: AITask) -> AITask:
        if task.tenant_id is None:
            raise ValueError("document task requires tenant_id")
        outbox_id = f"outbox-{task.task_id}-created"
        try:
            async with self._engine.begin() as connection:
                await connection.execute(
                    ingestion_tasks.insert().values(
                        **_task_values(task)
                    )
                )
                await _append_event(
                    connection,
                    TaskEvent(
                        event_id=f"event-{task.task_id}-0",
                        task_id=task.task_id,
                        event_type="TASK_CREATED",
                        sequence=0,
                        occurred_at=_utc(task.created_at),
                        stage="queued",
                        progress=0,
                        message=None,
                        payload=EmptyPayload(),
                    ),
                )
                await connection.execute(
                    document_task_outbox.insert().values(
                        outbox_id=outbox_id,
                        task_id=task.task_id,
                        event_type="DOCUMENT_INGESTION_QUEUED",
                        payload_json={
                            "taskId": task.task_id,
                            "taskType": task.task_type,
                            "tenantId": task.tenant_id,
                            "idempotencyKey": task.idempotency_key,
                        },
                        attempts=0,
                        created_at=_utc(task.created_at),
                        published_at=None,
                    )
                )
        except IntegrityError as exc:
            raise ConflictError(
                "document task id or idempotency key already exists"
            ) from exc
        return task.model_copy(deep=True)

    async def get(self, task_id: str) -> AITask:
        async with self._engine.connect() as connection:
            row = (
                await connection.execute(
                    select(ingestion_tasks).where(
                        ingestion_tasks.c.task_id == task_id
                    )
                )
            ).mappings().one_or_none()
        if row is None:
            raise ResourceNotFoundError("task not found")
        return _task_from_row(row)

    async def update(self, task: AITask) -> AITask:
        if task.tenant_id is None:
            raise ValueError("document task requires tenant_id")
        async with self._engine.begin() as connection:
            result = await connection.execute(
                update(ingestion_tasks)
                .where(ingestion_tasks.c.task_id == task.task_id)
                .values(**_task_values(task))
            )
            if result.rowcount == 0:
                raise ResourceNotFoundError("task not found")
        return task.model_copy(deep=True)

    async def claim_task(
        self,
        task_id: str,
        *,
        claim_token: str,
        claimed_at: datetime,
        lease_duration: timedelta,
    ) -> AITask | None:
        if not claim_token.strip():
            raise ValueError("claim_token must be non-empty")
        if lease_duration.total_seconds() <= 0:
            raise ValueError("lease_duration must be positive")
        claimed_at = _utc(claimed_at)
        lease_expires_at = claimed_at + lease_duration
        async with self._engine.begin() as connection:
            result = await connection.execute(
                update(ingestion_tasks)
                .where(
                    ingestion_tasks.c.task_id == task_id,
                    ingestion_tasks.c.attempt < ingestion_tasks.c.max_attempts,
                    (
                        (ingestion_tasks.c.status == "QUEUED")
                        | (
                            (ingestion_tasks.c.status == "RUNNING")
                            & (
                                ingestion_tasks.c.claim_token.is_(None)
                                | (
                                    ingestion_tasks.c.lease_expires_at
                                    <= claimed_at
                                )
                            )
                        )
                    ),
                )
                .values(
                    status="RUNNING",
                    attempt=ingestion_tasks.c.attempt + 1,
                    progress=0,
                    current_stage="authorizing",
                    error_json=None,
                    updated_at=claimed_at,
                    started_at=func.coalesce(
                        ingestion_tasks.c.started_at,
                        claimed_at,
                    ),
                    finished_at=None,
                    claim_token=claim_token,
                    claimed_at=claimed_at,
                    lease_expires_at=lease_expires_at,
                )
            )
            if result.rowcount == 0:
                return None
            row = (
                await connection.execute(
                    select(ingestion_tasks).where(
                        ingestion_tasks.c.task_id == task_id,
                        ingestion_tasks.c.claim_token == claim_token,
                        ingestion_tasks.c.status == "RUNNING",
                    )
                )
            ).mappings().one()
        return _task_from_row(row)

    async def complete_task(
        self,
        task_id: str,
        *,
        claim_token: str,
        result_ref: str,
        completed_at: datetime,
    ) -> AITask:
        if not claim_token.strip():
            raise ValueError("claim_token must be non-empty")
        if not result_ref.strip():
            raise ValueError("result_ref must be non-empty")
        completed_at = _utc(completed_at)
        async with self._engine.begin() as connection:
            result = await connection.execute(
                update(ingestion_tasks)
                .where(
                    ingestion_tasks.c.task_id == task_id,
                    ingestion_tasks.c.status == "RUNNING",
                    ingestion_tasks.c.claim_token == claim_token,
                )
                .values(
                    status="SUCCEEDED",
                    progress=100,
                    current_stage="completed",
                    result_ref=result_ref,
                    error_json=None,
                    updated_at=completed_at,
                    finished_at=completed_at,
                    claim_token=None,
                    claimed_at=None,
                    lease_expires_at=None,
                )
            )
            if result.rowcount == 0:
                raise ConflictError("document task claim is no longer valid")
            sequence = await _next_event_sequence(connection, task_id)
            await _append_event(
                connection,
                TaskEvent(
                    event_id=f"event-{task_id}-{sequence}",
                    task_id=task_id,
                    event_type="FINAL",
                    sequence=sequence,
                    occurred_at=completed_at,
                    stage="completed",
                    progress=100,
                    message=None,
                    payload=FinalPayload(result_ref=result_ref),
                ),
            )
            row = (
                await connection.execute(
                    select(ingestion_tasks).where(
                        ingestion_tasks.c.task_id == task_id
                    )
                )
            ).mappings().one()
        return _task_from_row(row)

    async def renew_task_claim(
        self,
        task_id: str,
        *,
        claim_token: str,
        renewed_at: datetime,
        lease_duration: timedelta,
    ) -> bool:
        if not claim_token.strip():
            raise ValueError("claim_token must be non-empty")
        if lease_duration.total_seconds() <= 0:
            raise ValueError("lease_duration must be positive")
        renewed_at = _utc(renewed_at)
        async with self._engine.begin() as connection:
            result = await connection.execute(
                update(ingestion_tasks)
                .where(
                    ingestion_tasks.c.task_id == task_id,
                    ingestion_tasks.c.status == "RUNNING",
                    ingestion_tasks.c.claim_token == claim_token,
                )
                .values(
                    updated_at=renewed_at,
                    lease_expires_at=renewed_at + lease_duration,
                )
            )
        return result.rowcount > 0

    async def fail_task(
        self,
        task_id: str,
        *,
        claim_token: str,
        error: PublicError,
        retryable: bool,
        failed_at: datetime,
    ) -> AITask:
        if not claim_token.strip():
            raise ValueError("claim_token must be non-empty")
        failed_at = _utc(failed_at)
        async with self._engine.begin() as connection:
            attempt_row = (
                await connection.execute(
                    select(
                        ingestion_tasks.c.attempt,
                        ingestion_tasks.c.max_attempts,
                    ).where(
                        ingestion_tasks.c.task_id == task_id,
                        ingestion_tasks.c.status == "RUNNING",
                        ingestion_tasks.c.claim_token == claim_token,
                    )
                )
            ).one_or_none()
            if attempt_row is None:
                raise ConflictError("document task claim is no longer valid")
            will_retry = (
                retryable
                and attempt_row.attempt < attempt_row.max_attempts
            )
            await connection.execute(
                update(ingestion_tasks)
                .where(
                    ingestion_tasks.c.task_id == task_id,
                    ingestion_tasks.c.status == "RUNNING",
                    ingestion_tasks.c.claim_token == claim_token,
                )
                .values(
                    status="QUEUED" if will_retry else "FAILED",
                    current_stage=(
                        "retry_scheduled" if will_retry else "failed"
                    ),
                    error_json=error.model_dump(mode="json"),
                    updated_at=failed_at,
                    finished_at=None if will_retry else failed_at,
                    claim_token=None,
                    claimed_at=None,
                    lease_expires_at=None,
                )
            )
            sequence = await _next_event_sequence(connection, task_id)
            if will_retry:
                event = TaskEvent(
                    event_id=f"event-{task_id}-{sequence}",
                    task_id=task_id,
                    event_type="PROGRESS",
                    sequence=sequence,
                    occurred_at=failed_at,
                    stage="retry_scheduled",
                    progress=0,
                    message="Retry scheduled",
                    payload=EmptyPayload(),
                )
            else:
                event = TaskEvent(
                    event_id=f"event-{task_id}-{sequence}",
                    task_id=task_id,
                    event_type="ERROR",
                    sequence=sequence,
                    occurred_at=failed_at,
                    stage="failed",
                    progress=None,
                    message=error.message,
                    payload=error,
                )
            await _append_event(connection, event)
            row = (
                await connection.execute(
                    select(ingestion_tasks).where(
                        ingestion_tasks.c.task_id == task_id
                    )
                )
            ).mappings().one()
        return _task_from_row(row)

    async def list_events(
        self,
        task_id: str,
        *,
        after_event_id: str | None = None,
    ) -> list[TaskEvent]:
        async with self._engine.connect() as connection:
            after_sequence = -1
            if after_event_id is not None:
                after_sequence = (
                    await connection.execute(
                        select(document_task_events.c.sequence).where(
                            document_task_events.c.task_id == task_id,
                            document_task_events.c.event_id == after_event_id,
                        )
                    )
                ).scalar_one_or_none()
                if after_sequence is None:
                    raise ResourceNotFoundError("task event not found")
            rows = (
                await connection.execute(
                    select(document_task_events)
                    .where(
                        document_task_events.c.task_id == task_id,
                        document_task_events.c.sequence > after_sequence,
                    )
                    .order_by(document_task_events.c.sequence)
                )
            ).mappings().all()
        return [_event_from_row(row) for row in rows]

    async def find_idempotent(
        self,
        *,
        tenant_id: str,
        owner_user_id: str,
        idempotency_key: str,
    ) -> AITask | None:
        async with self._engine.connect() as connection:
            row = (
                await connection.execute(
                    select(ingestion_tasks).where(
                        ingestion_tasks.c.tenant_id == tenant_id,
                        ingestion_tasks.c.owner_user_id == owner_user_id,
                        ingestion_tasks.c.idempotency_key
                        == idempotency_key,
                    )
                )
            ).mappings().one_or_none()
        return _task_from_row(row) if row is not None else None

    async def list_pending_outbox(
        self,
        *,
        limit: int = 100,
    ) -> list[DocumentTaskOutboxMessage]:
        if limit < 1:
            raise ValueError("limit must be positive")
        async with self._engine.connect() as connection:
            rows = (
                await connection.execute(
                    select(document_task_outbox)
                    .where(document_task_outbox.c.published_at.is_(None))
                    .order_by(
                        document_task_outbox.c.created_at,
                        document_task_outbox.c.outbox_id,
                    )
                    .limit(limit)
                )
            ).mappings().all()
        return [_outbox_from_row(row) for row in rows]

    async def claim_outbox(
        self,
        *,
        claim_token: str,
        claimed_at: datetime,
        lease_duration: timedelta,
    ) -> DocumentTaskOutboxMessage | None:
        if not claim_token.strip():
            raise ValueError("claim_token must be non-empty")
        if lease_duration.total_seconds() <= 0:
            raise ValueError("lease_duration must be positive")
        claimed_at = _utc(claimed_at)
        lease_expires_at = claimed_at + lease_duration
        async with self._engine.begin() as connection:
            candidate_id = (
                await connection.execute(
                    select(document_task_outbox.c.outbox_id)
                    .where(
                        document_task_outbox.c.published_at.is_(None),
                        (
                            document_task_outbox.c.claim_token.is_(None)
                            | (
                                document_task_outbox.c.lease_expires_at
                                <= claimed_at
                            )
                        ),
                    )
                    .order_by(
                        document_task_outbox.c.created_at,
                        document_task_outbox.c.outbox_id,
                    )
                    .limit(1)
                )
            ).scalar_one_or_none()
            if candidate_id is None:
                return None
            result = await connection.execute(
                update(document_task_outbox)
                .where(
                    document_task_outbox.c.outbox_id == candidate_id,
                    document_task_outbox.c.published_at.is_(None),
                    (
                        document_task_outbox.c.claim_token.is_(None)
                        | (
                            document_task_outbox.c.lease_expires_at
                            <= claimed_at
                        )
                    ),
                )
                .values(
                    claim_token=claim_token,
                    claimed_at=claimed_at,
                    lease_expires_at=lease_expires_at,
                    attempts=document_task_outbox.c.attempts + 1,
                    last_error=None,
                )
            )
            if result.rowcount == 0:
                return None
            row = (
                await connection.execute(
                    select(document_task_outbox).where(
                        document_task_outbox.c.outbox_id == candidate_id,
                        document_task_outbox.c.claim_token == claim_token,
                    )
                )
            ).mappings().one()
        return _outbox_from_row(row)

    async def mark_outbox_published(
        self,
        outbox_id: str,
        *,
        claim_token: str,
        published_at: datetime,
    ) -> None:
        async with self._engine.begin() as connection:
            result = await connection.execute(
                update(document_task_outbox)
                .where(
                    document_task_outbox.c.outbox_id == outbox_id,
                    document_task_outbox.c.claim_token == claim_token,
                    document_task_outbox.c.published_at.is_(None),
                )
                .values(
                    published_at=_utc(published_at),
                    claim_token=None,
                    claimed_at=None,
                    lease_expires_at=None,
                )
            )
            if result.rowcount == 0:
                raise ResourceNotFoundError("pending outbox message not found")

    async def release_outbox(
        self,
        outbox_id: str,
        *,
        claim_token: str,
        error: str,
        released_at: datetime,
    ) -> None:
        async with self._engine.begin() as connection:
            result = await connection.execute(
                update(document_task_outbox)
                .where(
                    document_task_outbox.c.outbox_id == outbox_id,
                    document_task_outbox.c.claim_token == claim_token,
                    document_task_outbox.c.published_at.is_(None),
                )
                .values(
                    claim_token=None,
                    claimed_at=None,
                    lease_expires_at=None,
                    last_error=error,
                )
            )
            if result.rowcount == 0:
                raise ResourceNotFoundError("claimed outbox message not found")


def _task_values(task: AITask) -> dict[str, object]:
    return {
        "task_id": task.task_id,
        "task_type": task.task_type,
        "status": task.status,
        "owner_user_id": task.owner_user_id,
        "tenant_id": task.tenant_id,
        "resource_ref_json": (
            task.resource_ref.model_dump(mode="json")
            if task.resource_ref is not None
            else None
        ),
        "idempotency_key": task.idempotency_key,
        "attempt": task.attempt,
        "max_attempts": task.max_attempts,
        "progress": task.progress,
        "current_stage": task.current_stage,
        "result_ref": task.result_ref,
        "error_json": (
            task.error.model_dump(mode="json")
            if task.error is not None
            else None
        ),
        "created_at": _utc(task.created_at),
        "updated_at": _utc(task.updated_at),
        "started_at": (
            _utc(task.started_at)
            if task.started_at is not None
            else None
        ),
        "finished_at": (
            _utc(task.finished_at)
            if task.finished_at is not None
            else None
        ),
    }


def _task_from_row(row: Any) -> AITask:
    return AITask(
        task_id=row.task_id,
        task_type=row.task_type,
        status=row.status,
        owner_user_id=row.owner_user_id,
        tenant_id=row.tenant_id,
        resource_ref=(
            ResourceRef.model_validate(row.resource_ref_json)
            if row.resource_ref_json is not None
            else None
        ),
        idempotency_key=row.idempotency_key,
        attempt=row.attempt,
        max_attempts=row.max_attempts,
        progress=row.progress,
        current_stage=row.current_stage,
        result_ref=row.result_ref,
        error=(
            PublicError.model_validate(row.error_json)
            if row.error_json is not None
            else None
        ),
        created_at=_utc(row.created_at),
        updated_at=_utc(row.updated_at),
        started_at=(
            _utc(row.started_at)
            if row.started_at is not None
            else None
        ),
        finished_at=(
            _utc(row.finished_at)
            if row.finished_at is not None
            else None
        ),
    )


async def _next_event_sequence(
    connection: Any,
    task_id: str,
) -> int:
    return (
        await connection.execute(
            select(
                func.coalesce(
                    func.max(document_task_events.c.sequence),
                    -1,
                )
            ).where(document_task_events.c.task_id == task_id)
        )
    ).scalar_one() + 1


async def _append_event(
    connection: Any,
    event: TaskEvent,
) -> None:
    await connection.execute(
        document_task_events.insert().values(
            event_id=event.event_id,
            task_id=event.task_id,
            event_type=event.event_type,
            sequence=event.sequence,
            occurred_at=_utc(event.occurred_at),
            stage=event.stage,
            progress=event.progress,
            message=event.message,
            payload_json=event.payload.model_dump(mode="json"),
        )
    )


def _event_from_row(row: Any) -> TaskEvent:
    return TaskEvent.model_validate(
        {
            "event_id": row.event_id,
            "task_id": row.task_id,
            "event_type": row.event_type,
            "sequence": row.sequence,
            "occurred_at": _utc(row.occurred_at),
            "stage": row.stage,
            "progress": row.progress,
            "message": row.message,
            "payload": row.payload_json,
        }
    )


def _outbox_from_row(row: Any) -> DocumentTaskOutboxMessage:
    return DocumentTaskOutboxMessage(
        outbox_id=row.outbox_id,
        task_id=row.task_id,
        event_type=row.event_type,
        payload=dict(row.payload_json),
        attempts=row.attempts,
        created_at=_utc(row.created_at),
        claim_token=row.claim_token,
        claimed_at=(
            _utc(row.claimed_at)
            if row.claimed_at is not None
            else None
        ),
        lease_expires_at=(
            _utc(row.lease_expires_at)
            if row.lease_expires_at is not None
            else None
        ),
        last_error=row.last_error,
    )


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)
