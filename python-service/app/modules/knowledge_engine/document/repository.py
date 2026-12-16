"""Document persistence boundary and an in-memory implementation for tests."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal, Protocol

from app.contracts.common import Page
from app.contracts.resources import (
    ParsedDocument,
)
from app.modules.knowledge_engine.schemas import (
    DocumentChunk,
    DocumentChunkSet,
)
from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.modules.knowledge_engine.document.processor import (
    DocumentProcessingResult,
)

type ResourceLifecycleStatus = Literal[
    "ACTIVE",
    "SUPERSEDED",
    "REVOKED",
    "DELETED",
]

class DocumentRepository(Protocol):
    """Persistence operations required by the Document domain service."""

    async def save(
        self,
        result: DocumentProcessingResult,
        *,
        tenant_id: str = "default",
    ) -> DocumentProcessingResult: ...

    async def get_result(
        self,
        document_id: str,
        *,
        tenant_id: str = "default",
        chunk_set_id: str | None = None,
    ) -> DocumentProcessingResult: ...

    async def get_document(
        self,
        document_id: str,
        *,
        tenant_id: str = "default",
    ) -> ParsedDocument: ...

    async def list_chunks(
        self,
        document_id: str,
        *,
        page: int,
        page_size: int,
        tenant_id: str = "default",
        chunk_set_id: str | None = None,
    ) -> Page[DocumentChunk]: ...

    async def list_chunk_sets(
        self,
        document_id: str,
        *,
        tenant_id: str = "default",
    ) -> list[DocumentChunkSet]: ...

    async def activate_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        tenant_id: str = "default",
    ) -> DocumentChunkSet: ...

    async def rollback_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        tenant_id: str = "default",
    ) -> DocumentChunkSet: ...

    async def set_resource_version_status(
        self,
        *,
        tenant_id: str,
        resource_id: str,
        resource_version: str | int,
        status: ResourceLifecycleStatus,
    ) -> None: ...


class InMemoryDocumentRepository:
    """Deterministic repository for local development and unit tests."""

    def __init__(self) -> None:
        self._documents: dict[tuple[str, str], ParsedDocument] = {}
        self._results_by_chunk_set: dict[
            tuple[str, str],
            DocumentProcessingResult,
        ] = {}
        self._chunk_sets_by_document: dict[
            tuple[str, str],
            dict[str, DocumentChunkSet],
        ] = {}
        self._active_chunk_set_by_document: dict[tuple[str, str], str] = {}
        self._document_by_resource_version: dict[
            tuple[str, str, str, str],
            str,
        ] = {}
        self._resource_status: dict[
            tuple[str, str],
            ResourceLifecycleStatus,
        ] = {}

    async def save(
        self,
        result: DocumentProcessingResult,
        *,
        tenant_id: str = "default",
    ) -> DocumentProcessingResult:
        _require_tenant(tenant_id)
        document = result.document
        version_key = (
            tenant_id,
            document.resource_id,
            type(document.resource_version).__name__,
            str(document.resource_version),
        )
        existing_document_id = self._document_by_resource_version.get(version_key)

        if (
            existing_document_id is not None
            and existing_document_id != document.document_id
        ):
            raise ConflictError(
                "resource version already has different content"
            )

        document_key = (tenant_id, document.document_id)
        existing_document = self._documents.get(document_key)
        if existing_document is not None:
            if self._status(document_key) != "ACTIVE":
                raise ConflictError(
                    "resource version is no longer active"
                )
            if (
                existing_document.model_dump(exclude={"created_at"})
                != document.model_dump(exclude={"created_at"})
            ):
                raise ConflictError(
                    "document id already has different metadata"
                )

        result_key = (tenant_id, result.chunk_set.chunk_set_id)
        existing_result = self._results_by_chunk_set.get(
            result_key
        )
        if existing_result is not None:
            if not _same_ingestion(existing_result, result):
                raise ConflictError(
                    "chunk set id already has different content"
                )
            return _copy_result(existing_result)

        if (
            result.chunk_set.document_id != document.document_id
            or result.chunk_set.resource_id != document.resource_id
            or result.chunk_set.resource_version != document.resource_version
            or result.chunk_set.course_id != document.course_id
            or any(
                chunk.chunk_set_id != result.chunk_set.chunk_set_id
                for chunk in result.chunks
            )
        ):
            raise ConflictError("chunk set does not match document content")

        self._documents[document_key] = document.model_copy(deep=True)
        self._resource_status[document_key] = "ACTIVE"
        self._document_by_resource_version[version_key] = document.document_id
        stored_chunk_set = result.chunk_set.model_copy(
            update={"status": "READY", "activated_at": None}
        )
        stored_result = _copy_result_with_chunk_set(
            result,
            stored_chunk_set,
        )
        self._results_by_chunk_set[
            (tenant_id, stored_chunk_set.chunk_set_id)
        ] = stored_result
        self._chunk_sets_by_document.setdefault(document_key, {})[
            stored_chunk_set.chunk_set_id
        ] = stored_chunk_set.model_copy(deep=True)
        return _copy_result(stored_result)

    async def get_result(
        self,
        document_id: str,
        *,
        tenant_id: str = "default",
        chunk_set_id: str | None = None,
    ) -> DocumentProcessingResult:
        _require_tenant(tenant_id)
        document_key = (tenant_id, document_id)
        if self._active_document(document_key) is None:
            raise ResourceNotFoundError("document not found")
        selected_chunk_set_id = chunk_set_id or (
            self._active_chunk_set_by_document.get(document_key)
        )
        if selected_chunk_set_id is None:
            raise ResourceNotFoundError("active chunk set not found")
        result = self._results_by_chunk_set.get(
            (tenant_id, selected_chunk_set_id)
        )
        if result is None or result.document.document_id != document_id:
            raise ResourceNotFoundError("chunk set not found")
        return _copy_result(result)

    async def get_document(
        self,
        document_id: str,
        *,
        tenant_id: str = "default",
    ) -> ParsedDocument:
        _require_tenant(tenant_id)
        document = self._active_document((tenant_id, document_id))
        if document is None:
            raise ResourceNotFoundError("document not found")
        return document.model_copy(deep=True)

    async def list_chunks(
        self,
        document_id: str,
        *,
        page: int,
        page_size: int,
        tenant_id: str = "default",
        chunk_set_id: str | None = None,
    ) -> Page[DocumentChunk]:
        if page < 1 or page_size < 1:
            raise ValueError("page and page_size must be positive")

        _require_tenant(tenant_id)
        document_key = (tenant_id, document_id)
        if self._active_document(document_key) is None:
            raise ResourceNotFoundError("document not found")
        selected_chunk_set_id = chunk_set_id or (
            self._active_chunk_set_by_document.get(document_key)
        )
        if selected_chunk_set_id is None:
            raise ResourceNotFoundError("active chunk set not found")
        result = self._results_by_chunk_set.get(
            (tenant_id, selected_chunk_set_id)
        )
        if result is None or result.document.document_id != document_id:
            raise ResourceNotFoundError("chunk set not found")

        offset = (page - 1) * page_size
        total = len(result.chunks)
        items = [
            chunk.model_copy(deep=True)
            for chunk in result.chunks[offset : offset + page_size]
        ]
        return Page(
            items=items,
            page=page,
            page_size=page_size,
            total=total,
            has_next=offset + len(items) < total,
        )

    async def list_chunk_sets(
        self,
        document_id: str,
        *,
        tenant_id: str = "default",
    ) -> list[DocumentChunkSet]:
        _require_tenant(tenant_id)
        document_key = (tenant_id, document_id)
        if self._active_document(document_key) is None:
            raise ResourceNotFoundError("document not found")
        chunk_sets = self._chunk_sets_by_document.get(document_key, {})
        return sorted(
            (
                chunk_set.model_copy(deep=True)
                for chunk_set in chunk_sets.values()
            ),
            key=lambda chunk_set: (
                chunk_set.created_at,
                chunk_set.chunk_set_id,
            ),
        )

    async def activate_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        tenant_id: str = "default",
    ) -> DocumentChunkSet:
        _require_tenant(tenant_id)
        if self._active_document((tenant_id, document_id)) is None:
            raise ResourceNotFoundError("document not found")
        target = self._require_chunk_set(tenant_id, document_id, chunk_set_id)
        if target.status == "FAILED":
            raise ConflictError("failed chunk set cannot be activated")
        if target.status == "ACTIVE":
            return target.model_copy(deep=True)

        document_key = (tenant_id, document_id)
        previous_id = self._active_chunk_set_by_document.get(document_key)
        if previous_id is not None and previous_id != chunk_set_id:
            previous = self._require_chunk_set(
                tenant_id,
                document_id,
                previous_id,
            )
            superseded = previous.model_copy(update={"status": "SUPERSEDED"})
            self._store_chunk_set(tenant_id, superseded)

        activated = target.model_copy(
            update={
                "status": "ACTIVE",
                "activated_at": datetime.now(UTC),
            }
        )
        self._store_chunk_set(tenant_id, activated)
        self._active_chunk_set_by_document[document_key] = chunk_set_id
        return activated.model_copy(deep=True)

    async def rollback_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        tenant_id: str = "default",
    ) -> DocumentChunkSet:
        return await self.activate_chunk_set(
            document_id,
            chunk_set_id,
            tenant_id=tenant_id,
        )

    async def set_resource_version_status(
        self,
        *,
        tenant_id: str,
        resource_id: str,
        resource_version: str | int,
        status: ResourceLifecycleStatus,
    ) -> None:
        _require_tenant(tenant_id)
        kind = "int" if isinstance(resource_version, int) else "str"
        document_id = self._document_by_resource_version.get(
            (tenant_id, resource_id, kind, str(resource_version))
        )
        if document_id is None:
            raise ResourceNotFoundError("resource version not found")
        if status == "ACTIVE":
            for key, document in self._documents.items():
                if (
                    key != (tenant_id, document_id)
                    and document.resource_id == resource_id
                    and self._status(key) == "ACTIVE"
                ):
                    self._resource_status[key] = "SUPERSEDED"
        self._resource_status[(tenant_id, document_id)] = status

    def _active_document(
        self,
        key: tuple[str, str],
    ) -> ParsedDocument | None:
        if self._status(key) != "ACTIVE":
            return None
        return self._documents.get(key)

    def _status(self, key: tuple[str, str]) -> ResourceLifecycleStatus:
        return self._resource_status.get(key, "ACTIVE")

    def _require_chunk_set(
        self,
        tenant_id: str,
        document_id: str,
        chunk_set_id: str,
    ) -> DocumentChunkSet:
        chunk_set = self._chunk_sets_by_document.get(
            (tenant_id, document_id),
            {},
        ).get(chunk_set_id)
        if chunk_set is None:
            raise ResourceNotFoundError("chunk set not found")
        return chunk_set

    def _store_chunk_set(
        self,
        tenant_id: str,
        chunk_set: DocumentChunkSet,
    ) -> None:
        self._chunk_sets_by_document.setdefault(
            (tenant_id, chunk_set.document_id),
            {},
        )[chunk_set.chunk_set_id] = chunk_set.model_copy(deep=True)
        result_key = (tenant_id, chunk_set.chunk_set_id)
        result = self._results_by_chunk_set.get(result_key)
        if result is not None:
            self._results_by_chunk_set[result_key] = (
                _copy_result_with_chunk_set(result, chunk_set)
            )


def _require_tenant(tenant_id: str) -> None:
    if not tenant_id.strip():
        raise ValueError("tenant_id must be non-empty")


def _same_ingestion(
    left: DocumentProcessingResult,
    right: DocumentProcessingResult,
) -> bool:
    if left.cleaning_report != right.cleaning_report:
        return False
    if (
        left.chunk_set.model_dump(
            exclude={"status", "created_at", "activated_at"}
        )
        != right.chunk_set.model_dump(
            exclude={"status", "created_at", "activated_at"}
        )
    ):
        return False
    if (
        left.document.model_dump(exclude={"created_at"})
        != right.document.model_dump(exclude={"created_at"})
    ):
        return False
    if len(left.chunks) != len(right.chunks):
        return False
    return all(
        left_chunk.model_dump(exclude={"created_at"})
        == right_chunk.model_dump(exclude={"created_at"})
        for left_chunk, right_chunk in zip(left.chunks, right.chunks, strict=True)
    )


def _copy_result(result: DocumentProcessingResult) -> DocumentProcessingResult:
    return _copy_result_with_chunk_set(result, result.chunk_set)


def _copy_result_with_chunk_set(
    result: DocumentProcessingResult,
    chunk_set: DocumentChunkSet,
) -> DocumentProcessingResult:
    return DocumentProcessingResult(
        document=result.document.model_copy(deep=True),
        chunk_set=chunk_set.model_copy(deep=True),
        chunks=tuple(chunk.model_copy(deep=True) for chunk in result.chunks),
        raw_artifact_json=result.raw_artifact_json,
        cleaning_report=result.cleaning_report,
    )
