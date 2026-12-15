"""Application service for the minimal Document ingestion workflow."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.contracts.common import ErrorCode, Page, PublicError
from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import (
    DocumentChunk as PublicDocumentChunk,
    ParsedDocument,
    ResourceRef,
)
from app.contracts.tasks import AITask, TaskAccepted, TaskEvent
from app.core.exceptions import (
    AuthorizationError,
    ConflictError,
    DependencyUnavailableError,
    ServiceError,
    ValidationError,
)
from app.modules.knowledge_engine.document.access import DocumentAccessPolicy
from app.modules.knowledge_engine.document.conversion import (
    ConversionResult,
    DocumentConverter,
    is_legacy_office_resource,
)
from app.modules.knowledge_engine.document.errors import (
    DocumentProcessingError,
    public_document_error,
)
from app.modules.knowledge_engine.document.processor import (
    ChunkingConfig,
    DocumentProcessingResult,
    process_resource,
)
from app.modules.knowledge_engine.document.parser import ParserRegistry
from app.modules.knowledge_engine.document.repository import (
    DocumentRepository,
    ResourceLifecycleStatus,
)
from app.modules.knowledge_engine.document.source import ResourceContentReader
from app.modules.knowledge_engine.document.task import (
    DocumentTaskPrincipalResolver,
    DocumentTaskStore,
)
from app.modules.knowledge_engine.schemas import (
    DocumentChunk,
    DocumentChunkSet,
)

type Clock = Callable[[], datetime]


class DocumentApplicationService:
    """Coordinates parsing, chunking, persistence, and queries.

    Public methods require a verified principal and enforce the configured
    resource access policy before reading or returning document content.
    """

    def __init__(
        self,
        repository: DocumentRepository,
        *,
        clock: Clock | None = None,
        chunking: ChunkingConfig | None = None,
        parser_registry: ParserRegistry | None = None,
        content_reader: ResourceContentReader | None = None,
        access_policy: DocumentAccessPolicy | None = None,
        converter: DocumentConverter | None = None,
        max_content_bytes: int | None = None,
        task_store: DocumentTaskStore | None = None,
        principal_resolver: DocumentTaskPrincipalResolver | None = None,
        task_max_attempts: int = 3,
        task_lease_duration: timedelta = timedelta(seconds=30),
        task_claim_token_factory: Callable[[], str] | None = None,
    ) -> None:
        if max_content_bytes is not None and max_content_bytes <= 0:
            raise ValueError("max_content_bytes must be positive")
        if task_max_attempts < 1:
            raise ValueError("task_max_attempts must be positive")
        if task_lease_duration.total_seconds() <= 0:
            raise ValueError("task_lease_duration must be positive")
        self._repository = repository
        self._clock = clock or (lambda: datetime.now(UTC))
        self._chunking = chunking
        self._parser_registry = parser_registry
        self._content_reader = content_reader
        self._access_policy = access_policy
        self._converter = converter
        self._max_content_bytes = max_content_bytes
        self._task_store = task_store
        self._principal_resolver = principal_resolver
        self._task_max_attempts = task_max_attempts
        self._task_lease_duration = task_lease_duration
        self._task_claim_token_factory = (
            task_claim_token_factory or (lambda: str(uuid4()))
        )

    async def submit_ingestion(
        self,
        resource: ResourceRef,
        principal: VerifiedUserContext,
        idempotency_key: str,
    ) -> TaskAccepted:
        if not idempotency_key.strip():
            raise ValidationError("idempotency_key must be non-empty")
        await self._ensure_can_ingest(principal, resource)
        store = self._require_task_store()
        tenant_id = self._principal_tenant(principal)
        existing = await store.find_idempotent(
            tenant_id=tenant_id,
            owner_user_id=principal.user_id,
            idempotency_key=idempotency_key,
        )
        if existing is not None:
            if existing.resource_ref != resource:
                raise ConflictError(
                    "idempotency key already used for another resource"
                )
            return _task_accepted(existing)

        now = self._clock()
        try:
            task = await store.create(
                AITask(
                    task_id=str(uuid4()),
                    task_type="DOCUMENT_INGESTION",
                    status="QUEUED",
                    owner_user_id=principal.user_id,
                    tenant_id=tenant_id,
                    resource_ref=resource,
                    idempotency_key=idempotency_key,
                    attempt=0,
                    max_attempts=self._task_max_attempts,
                    progress=0,
                    current_stage="queued",
                    result_ref=None,
                    error=None,
                    created_at=now,
                    updated_at=now,
                    started_at=None,
                    finished_at=None,
                )
            )
        except ConflictError:
            concurrent = await store.find_idempotent(
                tenant_id=tenant_id,
                owner_user_id=principal.user_id,
                idempotency_key=idempotency_key,
            )
            if concurrent is not None and concurrent.resource_ref == resource:
                return _task_accepted(concurrent)
            raise
        return _task_accepted(task)

    async def get_ingestion_task(
        self,
        task_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> AITask:
        task = await self._require_task_store().get(task_id)
        if (
            principal.tenant_id is None
            or task.tenant_id != principal.tenant_id
            or task.owner_user_id != principal.user_id
        ):
            raise AuthorizationError(
                "verified principal does not own the document task"
            )
        return task

    async def list_ingestion_events(
        self,
        task_id: str,
        *,
        principal: VerifiedUserContext,
        after_event_id: str | None = None,
    ) -> list[TaskEvent]:
        await self.get_ingestion_task(task_id, principal=principal)
        return await self._require_task_store().list_events(
            task_id,
            after_event_id=after_event_id,
        )

    async def execute_ingestion(self, task_id: str) -> ParsedDocument:
        store = self._require_task_store()
        claimed_at = self._clock()
        claim_token = self._task_claim_token_factory()
        running = await store.claim_task(
            task_id,
            claim_token=claim_token,
            claimed_at=claimed_at,
            lease_duration=self._task_lease_duration,
        )
        if running is None:
            task = await store.get(task_id)
            if task.status == "SUCCEEDED":
                if task.result_ref is None:
                    raise ConflictError(
                        "completed task has no document result"
                    )
                if task.resource_ref is None:
                    raise ValidationError(
                        "document task has no resource"
                    )
                principal = await self._resolve_task_principal(task)
                await self._ensure_can_ingest(
                    principal,
                    task.resource_ref,
                )
                return await self._repository.get_document(
                    task.result_ref,
                    tenant_id=self._principal_tenant(principal),
                )
            if task.status == "RUNNING":
                raise ConflictError("document task is already running")
            if task.attempt >= task.max_attempts:
                raise ConflictError(
                    "document task has exhausted retry attempts"
                )
            raise ConflictError("document task cannot be claimed")

        resource = running.resource_ref

        heartbeat = asyncio.create_task(
            self._renew_task_claim(task_id, claim_token)
        )
        try:
            try:
                if resource is None:
                    raise ValidationError("document task has no resource")
                principal = await self._resolve_task_principal(running)
                result = await self.ingest_resource(
                    resource,
                    principal=principal,
                )
            except Exception as exc:
                await _stop_task(heartbeat)
                await store.fail_task(
                    task_id,
                    claim_token=claim_token,
                    error=_public_error(exc),
                    retryable=(
                        isinstance(exc, ServiceError)
                        and exc.retryable
                    ),
                    failed_at=self._clock(),
                )
                raise

            await _stop_task(heartbeat)
            await store.complete_task(
                task_id,
                claim_token=claim_token,
                result_ref=result.document.document_id,
                completed_at=self._clock(),
            )
            return result.document
        finally:
            await _stop_task(heartbeat)

    async def _renew_task_claim(
        self,
        task_id: str,
        claim_token: str,
    ) -> None:
        interval = (
            self._task_lease_duration.total_seconds() / 3
        )
        while True:
            await asyncio.sleep(interval)
            try:
                renewed = await self._require_task_store().renew_task_claim(
                    task_id,
                    claim_token=claim_token,
                    renewed_at=self._clock(),
                    lease_duration=self._task_lease_duration,
                )
            except Exception:
                return
            if not renewed:
                return

    async def _resolve_task_principal(
        self,
        task: AITask,
    ) -> VerifiedUserContext:
        resolver = self._principal_resolver
        if resolver is None:
            raise DependencyUnavailableError(
                "document task principal resolver is not configured"
            )
        principal = await resolver.resolve(task)
        if (
            task.tenant_id is None
            or principal.tenant_id != task.tenant_id
            or principal.user_id != task.owner_user_id
        ):
            raise AuthorizationError(
                "resolved principal does not match document task"
            )
        return principal

    def _require_task_store(self) -> DocumentTaskStore:
        if self._task_store is None:
            raise DependencyUnavailableError(
                "document task store is not configured"
            )
        return self._task_store

    async def ingest(
        self,
        resource: ResourceRef,
        content: bytes,
        *,
        principal: VerifiedUserContext,
    ) -> DocumentProcessingResult:
        tenant_id = self._principal_tenant(principal)
        await self._ensure_can_ingest(principal, resource)
        return await self._ingest_authorized(
            resource,
            content,
            tenant_id=tenant_id,
        )

    async def _ingest_authorized(
        self,
        resource: ResourceRef,
        content: bytes,
        *,
        tenant_id: str,
    ) -> DocumentProcessingResult:
        try:
            self._ensure_within_size_limit(len(content))
            resource, content = await self._convert_if_needed(resource, content)
            self._ensure_within_size_limit(len(content))
            result = process_resource(
                resource,
                content,
                created_at=self._clock(),
                chunking=self._chunking,
                registry=self._parser_registry,
            )
        except DocumentProcessingError as exc:
            raise public_document_error(exc) from exc
        return await self._repository.save(result, tenant_id=tenant_id)

    async def _convert_if_needed(
        self,
        resource: ResourceRef,
        content: bytes,
    ) -> tuple[ResourceRef, bytes]:
        if not is_legacy_office_resource(resource):
            return resource, content
        converter = self._converter
        if converter is None:
            return resource, content
        converted = await converter.convert(resource, content)
        if not isinstance(converted, ConversionResult):
            raise DependencyUnavailableError(
                "document converter returned an invalid result"
            )
        if not isinstance(converted.content, bytes):
            raise DependencyUnavailableError(
                "document converter returned invalid content"
            )
        if (
            converted.resource.resource_id != resource.resource_id
            or converted.resource.resource_version
            != resource.resource_version
            or type(converted.resource.resource_version)
            is not type(resource.resource_version)
            or converted.resource.course_id != resource.course_id
            or converted.resource.chapter_id != resource.chapter_id
            or converted.resource.resource_type != resource.resource_type
        ):
            raise DependencyUnavailableError(
                "document converter changed resource identity"
            )
        if is_legacy_office_resource(converted.resource):
            raise DocumentProcessingError(
                "LEGACY_FORMAT_REQUIRES_CONVERSION",
                "document converter did not produce DOCX or PPTX",
            )
        return converted.resource, converted.content

    async def ingest_resource(
        self,
        resource: ResourceRef,
        *,
        principal: VerifiedUserContext,
    ) -> DocumentProcessingResult:
        tenant_id = self._principal_tenant(principal)
        await self._ensure_can_ingest(principal, resource)

        declared_size = resource.object_ref.size_bytes
        if declared_size is not None:
            self._ensure_within_size_limit(declared_size)

        if self._content_reader is None:
            raise DependencyUnavailableError(
                "resource content reader is not configured"
            )

        content = await self._content_reader.read(resource)
        if not isinstance(content, bytes):
            raise DependencyUnavailableError(
                "resource content reader returned an invalid payload"
            )
        return await self._ingest_authorized(
            resource,
            content,
            tenant_id=tenant_id,
        )

    async def _ensure_can_ingest(
        self,
        principal: VerifiedUserContext,
        resource: ResourceRef,
    ) -> None:
        policy = self._access_policy
        if policy is None:
            raise AuthorizationError(
                "document access policy is not configured"
            )
        await policy.ensure_can_ingest(principal, resource)

    def _ensure_within_size_limit(self, size_bytes: int) -> None:
        if (
            self._max_content_bytes is not None
            and size_bytes > self._max_content_bytes
        ):
            raise ValidationError(
                f"resource size {size_bytes} exceeds "
                f"limit {self._max_content_bytes}"
            )

    async def get_document(
        self,
        document_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> ParsedDocument:
        policy = self._access_policy
        if policy is None:
            raise AuthorizationError(
                "document access policy is not configured"
            )
        tenant_id = self._principal_tenant(principal)
        document = await self._repository.get_document(
            document_id,
            tenant_id=tenant_id,
        )
        await policy.ensure_can_read(principal, document)
        return document

    async def list_chunks(
        self,
        document_id: str,
        *,
        page: int,
        page_size: int,
        chunk_set_id: str | None = None,
        principal: VerifiedUserContext,
    ) -> Page[PublicDocumentChunk]:
        """Return the unchanged cross-module DocumentChunk DTO."""

        detailed = await self.list_chunk_details(
            document_id,
            page=page,
            page_size=page_size,
            chunk_set_id=chunk_set_id,
            principal=principal,
        )
        return Page[PublicDocumentChunk](
            items=[chunk.to_public() for chunk in detailed.items],
            page=detailed.page,
            page_size=detailed.page_size,
            total=detailed.total,
            has_next=detailed.has_next,
        )

    async def list_chunk_details(
        self,
        document_id: str,
        *,
        page: int,
        page_size: int,
        chunk_set_id: str | None = None,
        principal: VerifiedUserContext,
    ) -> Page[DocumentChunk]:
        """Return A-owned chunks with Chunk Set version and source data."""

        if page < 1 or page_size < 1:
            raise ValidationError("page and page_size must be positive")
        policy = self._access_policy
        if policy is None:
            raise AuthorizationError(
                "document access policy is not configured"
            )
        tenant_id = self._principal_tenant(principal)
        document = await self._repository.get_document(
            document_id,
            tenant_id=tenant_id,
        )
        await policy.ensure_can_read(principal, document)
        return await self._repository.list_chunks(
            document_id,
            page=page,
            page_size=page_size,
            tenant_id=tenant_id,
            chunk_set_id=chunk_set_id,
        )

    async def set_resource_version_status(
        self,
        resource: ResourceRef,
        status: ResourceLifecycleStatus,
        *,
        principal: VerifiedUserContext,
    ) -> None:
        await self._ensure_can_ingest(principal, resource)
        await self._repository.set_resource_version_status(
            tenant_id=self._principal_tenant(principal),
            resource_id=resource.resource_id,
            resource_version=resource.resource_version,
            status=status,
        )

    async def list_chunk_sets(
        self,
        document_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> list[DocumentChunkSet]:
        document = await self.get_document(
            document_id,
            principal=principal,
        )
        tenant_id = self._principal_tenant(principal)
        return await self._repository.list_chunk_sets(
            document.document_id,
            tenant_id=tenant_id,
        )

    async def activate_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> DocumentChunkSet:
        tenant_id = self._principal_tenant(principal)
        await self._ensure_can_manage_chunk_sets(
            document_id,
            principal=principal,
        )
        return await self._repository.activate_chunk_set(
            document_id,
            chunk_set_id,
            tenant_id=tenant_id,
        )

    async def rollback_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> DocumentChunkSet:
        tenant_id = self._principal_tenant(principal)
        await self._ensure_can_manage_chunk_sets(
            document_id,
            principal=principal,
        )
        return await self._repository.rollback_chunk_set(
            document_id,
            chunk_set_id,
            tenant_id=tenant_id,
        )

    async def _ensure_can_manage_chunk_sets(
        self,
        document_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> None:
        policy = self._access_policy
        if policy is None:
            raise AuthorizationError(
                "document access policy is not configured"
            )
        tenant_id = self._principal_tenant(principal)
        document = await self._repository.get_document(
            document_id,
            tenant_id=tenant_id,
        )
        await policy.ensure_can_manage_chunk_sets(
            principal,
            document,
        )

    @staticmethod
    def _principal_tenant(
        principal: VerifiedUserContext,
    ) -> str:
        if principal.tenant_id is None:
            raise AuthorizationError(
                "verified principal has no tenant"
            )
        return principal.tenant_id


def _task_accepted(task: AITask) -> TaskAccepted:
    return TaskAccepted(
        task_id=task.task_id,
        status=task.status,
        status_url=f"/api/v1/internal/tasks/{task.task_id}",
        events_url=f"/api/v1/internal/tasks/{task.task_id}/events",
    )


def _public_error(error: Exception) -> PublicError:
    if isinstance(error, ServiceError):
        return PublicError(
            code=error.code,
            message=error.public_message,
        )
    return PublicError(
        code=ErrorCode.INTERNAL_ERROR,
        message="Internal service error",
    )


async def _stop_task(task: asyncio.Task[None]) -> None:
    if not task.done():
        task.cancel()
    with suppress(asyncio.CancelledError):
        await task
