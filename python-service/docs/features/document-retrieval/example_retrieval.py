"""Standalone Retrieval example with mock Document data and Fake Embedding.

Run from python-service/:
    uv run --locked python docs/features/document-retrieval/example_retrieval.py
"""

import asyncio
from datetime import UTC, datetime
import json

from app.contracts.common import Page
from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import (
    ParsedDocument,
    SourceLocator,
)
from app.modules.knowledge_engine.retrieval.catalog import CourseIndexCatalog
from app.modules.knowledge_engine.retrieval.embeddings import (
    FakeEmbeddingGateway,
)
from app.modules.knowledge_engine.retrieval.index import InMemoryBM25Index
from app.modules.knowledge_engine.retrieval.service import (
    RetrievalApplicationService,
)
from app.modules.knowledge_engine.retrieval.source import (
    DocumentServiceChunkSource,
)
from app.modules.knowledge_engine.retrieval.vector_index import (
    InMemoryVectorIndex,
)
from app.modules.knowledge_engine.schemas import (
    DocumentChunk,
    DocumentChunkSet,
)


CREATED_AT = datetime(2026, 12, 11, 15, 0, tzinfo=UTC)


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="teacher-retrieval-example",
        roles=("teacher",),
        permissions=("resource:read",),
        tenant_id="tenant-retrieval-example",
        token_issuer="example-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT.replace(year=2027),
        request_id="request-retrieval-example",
        session_id=None,
    )


def make_document() -> ParsedDocument:
    return ParsedDocument(
        resource_id="resource-trees",
        resource_version="03",
        document_id="document-trees",
        course_id="course-retrieval-example",
        parser_name="text",
        parser_version="1.0.0",
        status="SUCCEEDED",
        title="数据结构",
        sections=[],
        page_count=5,
        slide_count=None,
        transcript_ref=None,
        created_at=CREATED_AT,
    )


def make_chunk_set(document: ParsedDocument) -> DocumentChunkSet:
    return DocumentChunkSet(
        resource_id=document.resource_id,
        resource_version=document.resource_version,
        document_id=document.document_id,
        course_id=document.course_id,
        chunk_set_id="set-trees-example",
        chunker_name="text-window",
        chunker_version="1.0.0",
        chunk_config_hash="config-example",
        status="ACTIVE",
        created_at=CREATED_AT,
        activated_at=CREATED_AT,
    )


def make_chunks(
    document: ParsedDocument,
    chunk_set: DocumentChunkSet,
) -> tuple[DocumentChunk, ...]:
    return (
        DocumentChunk(
            resource_id=document.resource_id,
            resource_version=document.resource_version,
            document_id=document.document_id,
            course_id=document.course_id,
            chapter_id="chapter-trees",
            chunk_set_id=chunk_set.chunk_set_id,
            chunk_config_hash=chunk_set.chunk_config_hash,
            chunk_id="chunk-tree",
            parent_chunk_id=None,
            chunk_index=0,
            content="二叉树每个节点最多有两个子节点。",
            content_hash="sha256:chunk-tree",
            section_path=["数据结构", "树", "二叉树"],
            source_locator=SourceLocator(
                page_start=3,
                page_end=3,
                paragraph_index=0,
            ),
            chunker_name=chunk_set.chunker_name,
            chunker_version=chunk_set.chunker_version,
            metadata=None,
            created_at=CREATED_AT,
        ),
        DocumentChunk(
            resource_id=document.resource_id,
            resource_version=document.resource_version,
            document_id=document.document_id,
            course_id=document.course_id,
            chapter_id="chapter-queue",
            chunk_set_id=chunk_set.chunk_set_id,
            chunk_config_hash=chunk_set.chunk_config_hash,
            chunk_id="chunk-queue",
            parent_chunk_id=None,
            chunk_index=1,
            content="队列遵循先进先出原则。",
            content_hash="sha256:chunk-queue",
            section_path=["数据结构", "队列"],
            source_locator=SourceLocator(
                page_start=5,
                page_end=5,
                paragraph_index=1,
            ),
            chunker_name=chunk_set.chunker_name,
            chunker_version=chunk_set.chunker_version,
            metadata=None,
            created_at=CREATED_AT,
        ),
    )


class MockDocumentService:
    def __init__(
        self,
        document: ParsedDocument,
        chunk_set: DocumentChunkSet,
        chunks: tuple[DocumentChunk, ...],
    ) -> None:
        self.document = document
        self.chunk_set = chunk_set
        self.chunks = chunks

    async def get_document(
        self,
        document_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> ParsedDocument:
        if document_id != self.document.document_id:
            raise LookupError("document not found")
        return self.document

    async def list_chunk_sets(
        self,
        document_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> list[DocumentChunkSet]:
        return [self.chunk_set]

    async def list_chunk_details(
        self,
        document_id: str,
        *,
        page: int,
        page_size: int,
        chunk_set_id: str | None = None,
        principal: VerifiedUserContext,
    ) -> Page[DocumentChunk]:
        selected = tuple(
            chunk
            for chunk in self.chunks
            if chunk_set_id is None
            or chunk.chunk_set_id == chunk_set_id
        )
        start = (page - 1) * page_size
        end = start + page_size
        return Page(
            items=list(selected[start:end]),
            page=page,
            page_size=page_size,
            total=len(selected),
            has_next=end < len(selected),
        )


class ExampleAccessPolicy:
    async def ensure_can_search_course(
        self,
        principal: VerifiedUserContext,
        course_id: str,
    ) -> None:
        return None

    async def filter_chunks(
        self,
        principal: VerifiedUserContext,
        course_id: str,
        chunks: tuple[DocumentChunk, ...],
    ) -> tuple[DocumentChunk, ...]:
        return chunks


async def run_example() -> dict[str, object]:
    principal = make_principal()
    document = make_document()
    chunk_set = make_chunk_set(document)
    chunks = make_chunks(document, chunk_set)
    source = DocumentServiceChunkSource(
        MockDocumentService(document, chunk_set, chunks)
    )
    snapshot = await source.load_active_chunk_set(
        document.document_id,
        principal=principal,
    )
    catalog = CourseIndexCatalog(
        lexical_index_factory=InMemoryBM25Index,
        dense_index_factory=lambda: InMemoryVectorIndex(
            FakeEmbeddingGateway(dimension=64)
        ),
    )
    await catalog.upsert(snapshot)
    service = RetrievalApplicationService(
        course_index=catalog,
        access_policy=ExampleAccessPolicy(),
        trace_id_factory=lambda: "retrieval-example-trace",
    )
    result = await service.search_detailed(
        "二叉树 子节点",
        course_id=document.course_id,
        principal=principal,
        top_k=3,
    )
    evidence = result.evidences[0]
    assert evidence.source_reference is not None
    return {
        "courseId": result.course_id,
        "strategy": result.strategy,
        "indexVersion": result.index_version,
        "embeddingModelVersion": result.embedding_model_version,
        "warnings": result.warnings,
        "evidenceCount": len(result.evidences),
        "firstEvidence": {
            "resourceId": evidence.resource_id,
            "resourceVersion": evidence.resource_version,
            "chunkId": evidence.chunk_id,
            "chapterId": evidence.chapter_id,
            "content": evidence.content,
            "pageStart": evidence.source_locator.page_start,
            "pageEnd": evidence.source_locator.page_end,
            "paragraphIndex": evidence.source_locator.paragraph_index,
            "sourceReference": evidence.source_reference.model_dump(
                mode="json",
                by_alias=True,
            ),
        },
    }


def main() -> None:
    print(
        json.dumps(
            asyncio.run(run_example()),
            ensure_ascii=False,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
