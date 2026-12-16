"""Composition root for the Document module."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.config import Settings
from app.modules.knowledge_engine.document.access import (
    DocumentAccessPolicy,
)
from app.modules.knowledge_engine.document.conversion import (
    DocumentConverter,
)
from app.modules.knowledge_engine.document.mineru import (
    build_mineru_registry,
)
from app.modules.knowledge_engine.document.parser import ParserRegistry
from app.modules.knowledge_engine.document.processor import (
    ChunkingConfig,
)
from app.modules.knowledge_engine.document.repository import (
    DocumentRepository,
)
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)
from app.modules.knowledge_engine.document.source import (
    ResourceContentReader,
)
from app.modules.knowledge_engine.document.sqlalchemy_repository import (
    SqlAlchemyDocumentRepository,
)
from app.modules.knowledge_engine.document.sqlalchemy_task_store import (
    SqlAlchemyDocumentTaskStore,
)
from app.modules.knowledge_engine.document.task import (
    DocumentTaskPrincipalResolver,
    DocumentTaskStore,
)


@dataclass(slots=True)
class DocumentRuntime:
    """Constructed Document service and optional engine owned by this runtime."""

    service: DocumentApplicationService
    engine: AsyncEngine | None = None
    owns_engine: bool = False

    async def aclose(self) -> None:
        """Dispose the engine only when this runtime created it."""
        if self.owns_engine and self.engine is not None:
            await self.engine.dispose()


def build_document_runtime(
    settings: Settings,
    *,
    content_reader: ResourceContentReader,
    access_policy: DocumentAccessPolicy,
    repository: DocumentRepository | None = None,
    engine: AsyncEngine | None = None,
    parser_registry: ParserRegistry | None = None,
    parser_factory: Callable[..., object] | None = None,
    task_store: DocumentTaskStore | None = None,
    principal_resolver: DocumentTaskPrincipalResolver | None = None,
    converter: DocumentConverter | None = None,
    chunking: ChunkingConfig | None = None,
    max_content_bytes: int | None = None,
    clock: Callable[[], datetime] | None = None,
    task_max_attempts: int = 3,
    task_lease_duration: timedelta = timedelta(seconds=30),
    task_claim_token_factory: Callable[[], str] | None = None,
) -> DocumentRuntime:
    """Build a runnable Document service without global app wiring."""
    owns_engine = False
    if repository is None:
        if engine is None:
            if settings.database_url is None:
                raise ValueError(
                    "DATABASE_URL or an injected engine is required"
                )
            engine = create_async_engine(
                settings.database_url.get_secret_value()
            )
            owns_engine = True
        repository = SqlAlchemyDocumentRepository(engine)

    if task_store is None and engine is not None:
        task_store = SqlAlchemyDocumentTaskStore(engine)

    registry = parser_registry
    if registry is None:
        registry = build_mineru_registry(
            settings,
            parser_factory=parser_factory,
        )

    service = DocumentApplicationService(
        repository=repository,
        clock=clock or (lambda: datetime.now(UTC)),
        chunking=chunking,
        parser_registry=registry,
        content_reader=content_reader,
        access_policy=access_policy,
        converter=converter,
        max_content_bytes=max_content_bytes,
        task_store=task_store,
        principal_resolver=principal_resolver,
        task_max_attempts=task_max_attempts,
        task_lease_duration=task_lease_duration,
        task_claim_token_factory=task_claim_token_factory,
    )
    return DocumentRuntime(
        service=service,
        engine=engine,
        owns_engine=owns_engine,
    )
