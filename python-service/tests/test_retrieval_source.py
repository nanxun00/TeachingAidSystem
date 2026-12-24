"""Tests for loading an active Chunk Set through the public Document service."""

import asyncio
from datetime import UTC, datetime

import pytest

from app.contracts.common import Page
from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import (
    ParsedDocument,
    SourceLocator,
)
from app.modules.knowledge_engine.schemas import (
    DocumentChunk,
    DocumentChunkSet,
)
from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.modules.knowledge_engine.retrieval.source import (
    DocumentServiceChunkSource,
)


CREATED_AT = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="teacher-1",
        roles=("teacher",),
        permissions=("resource:read",),
        tenant_id="tenant-a",
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT.replace(year=2027),
        request_id="request-source",
        session_id=None,
    )


def make_document() -> ParsedDocument:
    return ParsedDocument(
        document_id="doc-1",
        resource_id="resource-1",
        resource_version="03",
        course_id="course-1",
        parser_name="text",
        parser_version="1.0.0",
        status="SUCCEEDED",
        title="数据结构",
        sections=[],
        page_count=4,
        slide_count=None,
        transcript_ref=None,
        created_at=CREATED_AT,
    )


def make_chunk_set(
    chunk_set_id: str = "set-active",
    *,
    status: str = "ACTIVE",
    chunk_config_hash: str = "config-active",
) -> DocumentChunkSet:
    return DocumentChunkSet(
        chunk_set_id=chunk_set_id,
        document_id="doc-1",
        resource_id="resource-1",
        resource_version="03",
        course_id="course-1",
        chunker_name="text-window",
        chunker_version="1.0.0",
        chunk_config_hash=chunk_config_hash,
        status=status,
        created_at=CREATED_AT,
        activated_at=CREATED_AT if status == "ACTIVE" else None,
    )


def make_chunk(
    chunk_id: str,
    chunk_index: int,
    *,
    chunk_set_id: str = "set-active",
) -> DocumentChunk:
    return DocumentChunk(
        chunk_id=chunk_id,
        chunk_set_id=chunk_set_id,
        chunk_config_hash="config-active",
        document_id="doc-1",
        resource_id="resource-1",
        resource_version="03",
        course_id="course-1",
        chapter_id="chapter-1",
        parent_chunk_id=None,
        chunk_index=chunk_index,
        content=f"教学片段 {chunk_index}",
        content_hash=f"sha256:{chunk_id}",
        section_path=["数据结构"],
        source_locator=SourceLocator(
            page_start=chunk_index + 1,
            page_end=chunk_index + 1,
            paragraph_index=chunk_index,
        ),
        chunker_name="text-window",
        chunker_version="1.0.0",
        metadata=None,
        created_at=CREATED_AT,
    )


class FakeDocumentService:
    def __init__(
        self,
        *,
        document: ParsedDocument | None = None,
        chunk_sets: tuple[DocumentChunkSet, ...] = (),
        chunks: tuple[DocumentChunk, ...] = (),
        page_size: int = 2,
        filter_by_active_set: bool = True,
    ) -> None:
        self.document = document
        self.chunk_sets = chunk_sets
        self.chunks = chunks
        self.page_size = page_size
        self.filter_by_active_set = filter_by_active_set
        self.chunk_set_reads = 0
        self.chunk_reads: list[int] = []

    async def get_document(
        self,
        document_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> ParsedDocument:
        if self.document is None or self.document.document_id != document_id:
            raise ResourceNotFoundError("document not found")
        return self.document

    async def list_chunk_sets(
        self,
        document_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> list[DocumentChunkSet]:
        self.chunk_set_reads += 1
        return list(self.chunk_sets)

    async def list_chunk_details(
        self,
        document_id: str,
        *,
        page: int,
        page_size: int,
        chunk_set_id: str | None = None,
        principal: VerifiedUserContext,
    ) -> Page[DocumentChunk]:
        self.chunk_reads.append(page)
        target_set_id = chunk_set_id or next(
            chunk_set.chunk_set_id
            for chunk_set in self.chunk_sets
            if chunk_set.status == "ACTIVE"
        )
        active_chunks = [
            chunk
            for chunk in self.chunks
            if (
                not self.filter_by_active_set
                or chunk.chunk_set_id == target_set_id
            )
        ]
        start = (page - 1) * self.page_size
        end = start + self.page_size
        items = active_chunks[start:end]
        return Page(
            items=items,
            page=page,
            page_size=self.page_size,
            total=len(active_chunks),
            has_next=end < len(active_chunks),
        )


def test_source_loads_all_pages_of_the_active_chunk_set() -> None:
    document = make_document()
    active_set = make_chunk_set()
    ready_set = make_chunk_set(
        "set-ready",
        status="READY",
        chunk_config_hash="config-ready",
    )
    chunks = (
        make_chunk("chunk-1", 0),
        make_chunk("chunk-2", 1),
        make_chunk("chunk-3", 2),
        make_chunk(
            "chunk-ready",
            0,
            chunk_set_id="set-ready",
        ),
    )
    service = FakeDocumentService(
        document=document,
        chunk_sets=(ready_set, active_set),
        chunks=chunks,
    )
    source = DocumentServiceChunkSource(service)

    snapshot = asyncio.run(
        source.load_active_chunk_set(
            "doc-1",
            principal=make_principal(),
        )
    )

    assert snapshot.document == document
    assert snapshot.chunk_set == active_set
    assert [chunk.chunk_id for chunk in snapshot.chunks] == [
        "chunk-1",
        "chunk-2",
        "chunk-3",
    ]
    assert service.chunk_reads == [1, 2]
    assert service.chunk_set_reads == 2


def test_source_rejects_missing_active_chunk_set() -> None:
    service = FakeDocumentService(
        document=make_document(),
        chunk_sets=(make_chunk_set("set-ready", status="READY"),),
    )
    source = DocumentServiceChunkSource(service)

    with pytest.raises(ConflictError, match="active chunk set"):
        asyncio.run(
            source.load_active_chunk_set(
                "doc-1",
                principal=make_principal(),
            )
        )


def test_source_rejects_multiple_active_chunk_sets() -> None:
    service = FakeDocumentService(
        document=make_document(),
        chunk_sets=(
            make_chunk_set("set-one"),
            make_chunk_set("set-two"),
        ),
    )
    source = DocumentServiceChunkSource(service)

    with pytest.raises(ConflictError, match="multiple active chunk sets"):
        asyncio.run(
            source.load_active_chunk_set(
                "doc-1",
                principal=make_principal(),
            )
        )


def test_source_rejects_chunks_from_a_different_chunk_set() -> None:
    service = FakeDocumentService(
        document=make_document(),
        chunk_sets=(make_chunk_set(),),
        chunks=(make_chunk("chunk-other", 0, chunk_set_id="set-other"),),
        filter_by_active_set=False,
    )
    source = DocumentServiceChunkSource(service)

    with pytest.raises(ConflictError, match="active chunk set changed"):
        asyncio.run(
            source.load_active_chunk_set(
                "doc-1",
                principal=make_principal(),
            )
        )


def test_source_rejects_chunk_identity_that_disagrees_with_document() -> None:
    wrong_course = make_chunk("chunk-wrong-course", 0).model_copy(
        update={"course_id": "course-other"}
    )
    service = FakeDocumentService(
        document=make_document(),
        chunk_sets=(make_chunk_set(),),
        chunks=(wrong_course,),
        filter_by_active_set=False,
    )
    source = DocumentServiceChunkSource(service)

    with pytest.raises(ConflictError, match="chunk identity"):
        asyncio.run(
            source.load_active_chunk_set(
                "doc-1",
                principal=make_principal(),
            )
        )


def test_source_loads_a_specific_ready_chunk_set() -> None:
    active_set = make_chunk_set("set-active")
    ready_set = make_chunk_set(
        "set-ready",
        status="READY",
        chunk_config_hash="config-ready",
    )
    ready_chunk = make_chunk("chunk-ready", 0, chunk_set_id="set-ready")
    ready_chunk = ready_chunk.model_copy(
        update={"chunk_config_hash": "config-ready"}
    )
    service = FakeDocumentService(
        document=make_document(),
        chunk_sets=(active_set, ready_set),
        chunks=(make_chunk("chunk-active", 0), ready_chunk),
    )
    source = DocumentServiceChunkSource(service)

    snapshot = asyncio.run(
        source.load_chunk_set(
            "doc-1",
            "set-ready",
            principal=make_principal(),
        )
    )

    assert snapshot.chunk_set == ready_set
    assert [chunk.chunk_id for chunk in snapshot.chunks] == ["chunk-ready"]
