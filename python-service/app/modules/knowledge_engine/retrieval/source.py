"""Public Document service boundary for loading indexable Chunk Sets."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from app.contracts.common import Page
from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ParsedDocument
from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.modules.knowledge_engine.schemas import (
    DocumentChunk,
    DocumentChunkSet,
)


DEFAULT_CHUNK_PAGE_SIZE = 200


class DocumentChunkSetService(Protocol):
    """The public Document methods Retrieval is allowed to consume."""

    async def get_document(
        self,
        document_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> ParsedDocument: ...

    async def list_chunk_sets(
        self,
        document_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> list[DocumentChunkSet]: ...

    async def list_chunk_details(
        self,
        document_id: str,
        *,
        page: int,
        page_size: int,
        chunk_set_id: str | None = None,
        principal: VerifiedUserContext,
    ) -> Page[DocumentChunk]: ...


@dataclass(frozen=True, slots=True)
class ChunkSetSnapshot:
    """A complete, version-consistent view of one Chunk Set."""

    document: ParsedDocument
    chunk_set: DocumentChunkSet
    chunks: tuple[DocumentChunk, ...]


class DocumentServiceChunkSource:
    """Reads active chunks only through the public Document service."""

    def __init__(
        self,
        document_service: DocumentChunkSetService,
        *,
        page_size: int = DEFAULT_CHUNK_PAGE_SIZE,
    ) -> None:
        if page_size < 1:
            raise ValueError("page_size must be positive")
        self._document_service = document_service
        self._page_size = page_size

    async def load_active_chunk_set(
        self,
        document_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> ChunkSetSnapshot:
        document = await self._document_service.get_document(
            document_id,
            principal=principal,
        )
        chunk_set = await self._load_unique_active_set(
            document_id,
            principal=principal,
        )
        _validate_chunk_set_identity(document, chunk_set)
        snapshot = await self._load_chunk_set_snapshot(
            document,
            chunk_set,
            principal=principal,
        )
        current_active = await self._load_unique_active_set(
            document_id,
            principal=principal,
        )
        if current_active.chunk_set_id != chunk_set.chunk_set_id:
            raise ConflictError(
                "active chunk set changed while loading chunks"
            )
        return snapshot

    async def load_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> ChunkSetSnapshot:
        document = await self._document_service.get_document(
            document_id,
            principal=principal,
        )
        chunk_set = await self._load_chunk_set_by_id(
            document_id,
            chunk_set_id,
            principal=principal,
        )
        _validate_chunk_set_identity(document, chunk_set)
        snapshot = await self._load_chunk_set_snapshot(
            document,
            chunk_set,
            principal=principal,
        )
        current = await self._load_chunk_set_by_id(
            document_id,
            chunk_set_id,
            principal=principal,
        )
        if (
            current.chunk_config_hash != chunk_set.chunk_config_hash
            or current.resource_version != chunk_set.resource_version
            or type(current.resource_version)
            is not type(chunk_set.resource_version)
        ):
            raise ConflictError(
                "chunk set changed while loading chunks"
            )
        return snapshot

    async def _load_chunk_set_snapshot(
        self,
        document: ParsedDocument,
        chunk_set: DocumentChunkSet,
        *,
        principal: VerifiedUserContext,
    ) -> ChunkSetSnapshot:
        chunks: list[DocumentChunk] = []
        seen_chunk_ids: set[str] = set()
        page_number = 1
        while True:
            page = await self._document_service.list_chunk_details(
                document.document_id,
                page=page_number,
                page_size=self._page_size,
                chunk_set_id=chunk_set.chunk_set_id,
                principal=principal,
            )
            for chunk in page.items:
                if chunk.chunk_set_id != chunk_set.chunk_set_id:
                    raise ConflictError(
                        "active chunk set changed while loading chunks"
                    )
                _validate_chunk_identity(document, chunk_set, chunk)
                if chunk.chunk_id in seen_chunk_ids:
                    raise ConflictError(
                        "document service returned a duplicate chunk"
                    )
                seen_chunk_ids.add(chunk.chunk_id)
                chunks.append(chunk)
            if not page.has_next:
                break
            if not page.items:
                raise ConflictError(
                    "document service returned an empty non-final chunk page"
                )
            page_number += 1

        chunks.sort(key=lambda chunk: (chunk.chunk_index, chunk.chunk_id))
        snapshot = ChunkSetSnapshot(
            document=document,
            chunk_set=chunk_set,
            chunks=tuple(chunks),
        )
        validate_chunk_set_snapshot(snapshot)
        return snapshot

    async def _load_chunk_set_by_id(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> DocumentChunkSet:
        chunk_sets = await self._document_service.list_chunk_sets(
            document_id,
            principal=principal,
        )
        chunk_set = next(
            (
                candidate
                for candidate in chunk_sets
                if candidate.chunk_set_id == chunk_set_id
            ),
            None,
        )
        if chunk_set is None:
            raise ResourceNotFoundError("chunk set not found")
        if chunk_set.status == "FAILED":
            raise ConflictError("failed chunk set cannot be indexed")
        return chunk_set

    async def _load_unique_active_set(
        self,
        document_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> DocumentChunkSet:
        chunk_sets = await self._document_service.list_chunk_sets(
            document_id,
            principal=principal,
        )
        active_sets = [
            chunk_set
            for chunk_set in chunk_sets
            if chunk_set.status == "ACTIVE"
        ]
        if not active_sets:
            raise ConflictError("active chunk set not found")
        if len(active_sets) > 1:
            raise ConflictError("multiple active chunk sets found")
        return active_sets[0]


def _validate_chunk_set_identity(
    document: ParsedDocument,
    chunk_set: DocumentChunkSet,
) -> None:
    if (
        chunk_set.document_id != document.document_id
        or chunk_set.resource_id != document.resource_id
        or chunk_set.resource_version != document.resource_version
        or type(chunk_set.resource_version) is not type(document.resource_version)
        or chunk_set.course_id != document.course_id
    ):
        raise ConflictError(
            "active chunk set does not match its document identity"
        )


def _validate_chunk_identity(
    document: ParsedDocument,
    chunk_set: DocumentChunkSet,
    chunk: DocumentChunk,
) -> None:
    if (
        chunk.chunk_config_hash != chunk_set.chunk_config_hash
        or chunk.document_id != document.document_id
        or chunk.resource_id != document.resource_id
        or chunk.resource_version != document.resource_version
        or type(chunk.resource_version) is not type(document.resource_version)
        or chunk.course_id != document.course_id
    ):
        raise ConflictError(
            "chunk identity does not match the active chunk set"
        )


def validate_chunk_set_snapshot(snapshot: ChunkSetSnapshot) -> None:
    """Validate that a snapshot is internally version-consistent."""

    document = snapshot.document
    chunk_set = snapshot.chunk_set
    _validate_chunk_set_identity(document, chunk_set)
    seen_chunk_ids: set[str] = set()
    for chunk in snapshot.chunks:
        if chunk.chunk_set_id != chunk_set.chunk_set_id:
            raise ConflictError(
                "snapshot chunk identity belongs to another active chunk set"
            )
        try:
            _validate_chunk_identity(document, chunk_set, chunk)
        except ConflictError as exc:
            raise ConflictError(
                "snapshot chunk identity is inconsistent"
            ) from exc
        if chunk.chunk_id in seen_chunk_ids:
            raise ConflictError("snapshot contains a duplicate chunk")
        seen_chunk_ids.add(chunk.chunk_id)
