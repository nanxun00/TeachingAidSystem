"""Document ingestion task storage and principal resolution boundaries."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Protocol

from app.contracts.common import PublicError
from app.contracts.identity import VerifiedUserContext
from app.contracts.tasks import (
    AITask,
    EmptyPayload,
    FinalPayload,
    TaskEvent,
)
from app.core.exceptions import ResourceNotFoundError
from app.core.exceptions import ConflictError


class DocumentTaskStore(Protocol):
    """Persistence operations required by the public ingestion workflow."""

    async def create(self, task: AITask) -> AITask: ...

    async def get(self, task_id: str) -> AITask: ...

    async def update(self, task: AITask) -> AITask: ...

    async def claim_task(
        self,
        task_id: str,
        *,
        claim_token: str,
        claimed_at: datetime,
        lease_duration: timedelta,
    ) -> AITask | None: ...

    async def complete_task(
        self,
        task_id: str,
        *,
        claim_token: str,
        result_ref: str,
        completed_at: datetime,
    ) -> AITask: ...

    async def renew_task_claim(
        self,
        task_id: str,
        *,
        claim_token: str,
        renewed_at: datetime,
        lease_duration: timedelta,
    ) -> bool: ...

    async def fail_task(
        self,
        task_id: str,
        *,
        claim_token: str,
        error: PublicError,
        retryable: bool,
        failed_at: datetime,
    ) -> AITask: ...

    async def list_events(
        self,
        task_id: str,
        *,
        after_event_id: str | None = None,
    ) -> list[TaskEvent]: ...

    async def find_idempotent(
        self,
        *,
        tenant_id: str,
        owner_user_id: str,
        idempotency_key: str,
    ) -> AITask | None: ...


class DocumentTaskPrincipalResolver(Protocol):
    """Resolves the current verified principal before task execution."""

    async def resolve(self, task: AITask) -> VerifiedUserContext: ...


class InMemoryDocumentTaskStore:
    """Task store for local integration and public-service contract tests."""

    def __init__(self) -> None:
        self._tasks: dict[str, AITask] = {}
        self._idempotency: dict[tuple[str, str, str], str] = {}
        self._claims: dict[
            str,
            tuple[str, datetime],
        ] = {}
        self._events: dict[str, list[TaskEvent]] = {}

    async def create(self, task: AITask) -> AITask:
        if task.tenant_id is None or not task.tenant_id.strip():
            raise ValueError("document task requires tenant_id")
        idempotency_key = (
            task.tenant_id,
            task.owner_user_id,
            task.idempotency_key,
        )
        if (
            task.task_id in self._tasks
            or idempotency_key in self._idempotency
        ):
            raise ConflictError(
                "document task id or idempotency key already exists"
            )
        self._tasks[task.task_id] = task.model_copy(deep=True)
        self._idempotency[idempotency_key] = task.task_id
        self._events[task.task_id] = [
            TaskEvent(
                event_id=f"event-{task.task_id}-0",
                task_id=task.task_id,
                event_type="TASK_CREATED",
                sequence=0,
                occurred_at=task.created_at,
                stage="queued",
                progress=0,
                message=None,
                payload=EmptyPayload(),
            )
        ]
        return task.model_copy(deep=True)

    async def get(self, task_id: str) -> AITask:
        task = self._tasks.get(task_id)
        if task is None:
            raise ResourceNotFoundError("task not found")
        return task.model_copy(deep=True)

    async def update(self, task: AITask) -> AITask:
        if task.task_id not in self._tasks:
            raise ResourceNotFoundError("task not found")
        self._tasks[task.task_id] = task.model_copy(deep=True)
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
        task = self._tasks.get(task_id)
        if task is None or task.attempt >= task.max_attempts:
            return None
        current_claim = self._claims.get(task_id)
        if (
            task.status == "RUNNING"
            and current_claim is not None
            and current_claim[1] > claimed_at
        ):
            return None
        if task.status not in {"QUEUED", "RUNNING"}:
            return None
        running = task.model_copy(
            update={
                "status": "RUNNING",
                "attempt": task.attempt + 1,
                "progress": 0,
                "current_stage": "authorizing",
                "error": None,
                "updated_at": claimed_at,
                "started_at": task.started_at or claimed_at,
                "finished_at": None,
            }
        )
        self._tasks[task_id] = running
        self._claims[task_id] = (
            claim_token,
            claimed_at + lease_duration,
        )
        return running.model_copy(deep=True)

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
        task = self._assert_claim(task_id, claim_token)
        completed = task.model_copy(
            update={
                "status": "SUCCEEDED",
                "progress": 100,
                "current_stage": "completed",
                "result_ref": result_ref,
                "error": None,
                "updated_at": completed_at,
                "finished_at": completed_at,
            }
        )
        self._tasks[task_id] = completed
        self._claims.pop(task_id, None)
        self._append_event(
            TaskEvent(
                event_id=(
                    f"event-{task_id}-"
                    f"{len(self._events[task_id])}"
                ),
                task_id=task_id,
                event_type="FINAL",
                sequence=len(self._events[task_id]),
                occurred_at=completed_at,
                stage="completed",
                progress=100,
                message=None,
                payload=FinalPayload(result_ref=result_ref),
            )
        )
        return completed.model_copy(deep=True)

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
        task = self._tasks.get(task_id)
        current = self._claims.get(task_id)
        if (
            task is None
            or task.status != "RUNNING"
            or current is None
            or current[0] != claim_token
        ):
            return False
        self._claims[task_id] = (
            claim_token,
            renewed_at + lease_duration,
        )
        self._tasks[task_id] = task.model_copy(
            update={"updated_at": renewed_at}
        )
        return True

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
        task = self._assert_claim(task_id, claim_token)
        will_retry = retryable and task.attempt < task.max_attempts
        failed = task.model_copy(
            update={
                "status": "QUEUED" if will_retry else "FAILED",
                "current_stage": (
                    "retry_scheduled" if will_retry else "failed"
                ),
                "error": error,
                "updated_at": failed_at,
                "finished_at": None if will_retry else failed_at,
            }
        )
        self._tasks[task_id] = failed
        self._claims.pop(task_id, None)
        sequence = len(self._events[task_id])
        self._append_event(
            TaskEvent(
                event_id=f"event-{task_id}-{sequence}",
                task_id=task_id,
                event_type="PROGRESS" if will_retry else "ERROR",
                sequence=sequence,
                occurred_at=failed_at,
                stage=(
                    "retry_scheduled" if will_retry else "failed"
                ),
                progress=0 if will_retry else None,
                message="Retry scheduled" if will_retry else error.message,
                payload=EmptyPayload() if will_retry else error,
            )
        )
        return failed.model_copy(deep=True)

    async def list_events(
        self,
        task_id: str,
        *,
        after_event_id: str | None = None,
    ) -> list[TaskEvent]:
        events = self._events.get(task_id)
        if events is None:
            raise ResourceNotFoundError("task event not found")
        after_sequence = -1
        if after_event_id is not None:
            found = next(
                (
                    event.sequence
                    for event in events
                    if event.event_id == after_event_id
                ),
                None,
            )
            if found is None:
                raise ResourceNotFoundError("task event not found")
            after_sequence = found
        return [
            event.model_copy(deep=True)
            for event in events
            if event.sequence > after_sequence
        ]

    async def find_idempotent(
        self,
        *,
        tenant_id: str,
        owner_user_id: str,
        idempotency_key: str,
    ) -> AITask | None:
        task_id = self._idempotency.get(
            (tenant_id, owner_user_id, idempotency_key)
        )
        if task_id is None:
            return None
        return await self.get(task_id)

    def _assert_claim(self, task_id: str, claim_token: str) -> AITask:
        task = self._tasks.get(task_id)
        if (
            task is None
            or task.status != "RUNNING"
            or self._claims.get(task_id, (None, None))[0] != claim_token
        ):
            raise ConflictError("document task claim is no longer valid")
        return task

    def _append_event(self, event: TaskEvent) -> None:
        self._events[event.task_id].append(event.model_copy(deep=True))
