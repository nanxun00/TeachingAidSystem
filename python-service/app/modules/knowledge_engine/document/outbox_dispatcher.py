"""Document task outbox dispatcher with injectable delivery publisher."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import uuid4

from app.modules.knowledge_engine.document.sqlalchemy_task_store import (
    SqlAlchemyDocumentTaskStore,
)


class DocumentTaskPublisher(Protocol):
    async def publish(
        self,
        task_id: str,
        payload: dict[str, object],
    ) -> None: ...


class DocumentOutboxDispatcher:
    """Claims and publishes one pending Document task message at a time."""

    def __init__(
        self,
        *,
        store: SqlAlchemyDocumentTaskStore,
        publisher: DocumentTaskPublisher,
        clock: Callable[[], datetime] | None = None,
        token_factory: Callable[[], str] | None = None,
        lease_duration: timedelta = timedelta(seconds=30),
    ) -> None:
        if lease_duration.total_seconds() <= 0:
            raise ValueError("lease_duration must be positive")
        self._store = store
        self._publisher = publisher
        self._clock = clock or (lambda: datetime.now(UTC))
        self._token_factory = token_factory or (lambda: str(uuid4()))
        self._lease_duration = lease_duration

    async def dispatch_once(self) -> bool:
        claimed_at = self._clock()
        claim_token = self._token_factory()
        message = await self._store.claim_outbox(
            claim_token=claim_token,
            claimed_at=claimed_at,
            lease_duration=self._lease_duration,
        )
        if message is None:
            return False
        try:
            await self._publisher.publish(
                message.task_id,
                message.payload,
            )
        except Exception as exc:
            await self._store.release_outbox(
                message.outbox_id,
                claim_token=claim_token,
                error=str(exc) or type(exc).__name__,
                released_at=self._clock(),
            )
            return False
        await self._store.mark_outbox_published(
            message.outbox_id,
            claim_token=claim_token,
            published_at=self._clock(),
        )
        return True

    async def dispatch_batch(self, *, max_messages: int = 100) -> int:
        if max_messages < 1:
            raise ValueError("max_messages must be positive")
        published = 0
        for _ in range(max_messages):
            if not await self.dispatch_once():
                break
            published += 1
        return published
