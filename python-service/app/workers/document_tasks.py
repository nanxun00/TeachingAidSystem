"""Document ingestion worker entry point."""

from __future__ import annotations

from app.contracts.resources import ParsedDocument
from app.core.exceptions import ValidationError
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)


class DocumentTaskWorker:
    """Consumes one task id and delegates the idempotent workflow to Service."""

    def __init__(self, service: DocumentApplicationService) -> None:
        self._service = service

    async def run_once(self, task_id: str) -> ParsedDocument:
        if not task_id.strip():
            raise ValidationError("task_id must be non-empty")
        return await self._service.execute_ingestion(task_id)
