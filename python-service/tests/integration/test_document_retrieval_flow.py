"""Integration from Document parsing through course Retrieval."""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import (
    ObjectRef,
    ParsedDocument,
    ResourceRef,
)
from app.modules.knowledge_engine.schemas import DocumentChunk
from app.modules.knowledge_engine.document.access import DocumentAccessPolicy
from app.modules.knowledge_engine.document.parser import ParserRegistry
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)
from app.modules.knowledge_engine.document.sqlalchemy_repository import (
    SqlAlchemyDocumentRepository,
    create_document_schema,
)
from app.modules.knowledge_engine.document.text_parser import (
    TextMarkdownParser,
)
from app.modules.knowledge_engine.retrieval.activation import (
    CourseIndexBuildCoordinator,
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


CREATED_AT = datetime(2026, 12, 11, 14, 0, tzinfo=UTC)


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="teacher-integration",
        roles=("teacher",),
        permissions=("resource:read", "resource:manage"),
        tenant_id="tenant-integration",
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT.replace(year=2027),
        request_id="request-integration",
        session_id=None,
    )


def make_resource(resource_version: str) -> ResourceRef:
    return ResourceRef(
        resource_id="resource-integration",
        resource_version=resource_version,
        course_id="course-integration",
        chapter_id="chapter-trees",
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key=f"course-integration/{resource_version}.md",
        ),
        file_name=f"{resource_version}.md",
        mime_type="text/markdown",
    )


class DocumentPolicy(DocumentAccessPolicy):
    async def ensure_can_ingest(
        self,
        principal: VerifiedUserContext,
        resource: ResourceRef,
    ) -> None:
        return None

    async def ensure_can_read(
        self,
        principal: VerifiedUserContext,
        document: ParsedDocument,
    ) -> None:
        return None

    async def ensure_can_manage_chunk_sets(
        self,
        principal: VerifiedUserContext,
        document: ParsedDocument,
    ) -> None:
        return None


class RetrievalPolicy:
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


def make_catalog() -> CourseIndexCatalog:
    return CourseIndexCatalog(
        lexical_index_factory=InMemoryBM25Index,
        dense_index_factory=lambda: InMemoryVectorIndex(
            FakeEmbeddingGateway(dimension=32)
        ),
    )


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_document_parse_chunk_index_search_and_version_switch(
    tmp_path: Path,
) -> None:
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{(tmp_path / 'retrieval.db').as_posix()}"
    )
    await create_document_schema(engine)
    document_service = DocumentApplicationService(
        repository=SqlAlchemyDocumentRepository(engine),
        access_policy=DocumentPolicy(),
        parser_registry=ParserRegistry(parsers=(TextMarkdownParser(),)),
        clock=lambda: CREATED_AT,
    )
    source = DocumentServiceChunkSource(document_service)
    catalog = make_catalog()
    coordinator = CourseIndexBuildCoordinator(catalog=catalog)
    retrieval = RetrievalApplicationService(
        course_index=catalog,
        access_policy=RetrievalPolicy(),
    )
    principal = make_principal()

    first = await document_service.ingest(
        make_resource("01"),
        "# 树结构\n\n二叉树每个节点最多有两个子节点。".encode(),
        principal=principal,
    )
    first_snapshot = await source.load_chunk_set(
        first.document.document_id,
        first.chunk_set.chunk_set_id,
        principal=principal,
    )
    await coordinator.build_validate_activate_and_index(
        first_snapshot,
        principal=principal,
        lifecycle_service=document_service,
    )

    first_results = await retrieval.search(
        "二叉树 子节点",
        course_id="course-integration",
        principal=principal,
        top_k=5,
    )
    assert first_results.evidences
    assert first_results.evidences[0].resource_version == "01"
    assert first_results.evidences[0].source_locator.paragraph_index is not None

    second = await document_service.ingest(
        make_resource("02"),
        "# 队列\n\n队列遵循先进先出原则。".encode(),
        principal=principal,
    )
    second_snapshot = await source.load_chunk_set(
        second.document.document_id,
        second.chunk_set.chunk_set_id,
        principal=principal,
    )
    await coordinator.build_validate_activate_and_index(
        second_snapshot,
        principal=principal,
        lifecycle_service=document_service,
    )

    old_version_results = await retrieval.search(
        "二叉树",
        course_id="course-integration",
        principal=principal,
        top_k=5,
    )
    new_version_results = await retrieval.search(
        "队列 先进先出",
        course_id="course-integration",
        principal=principal,
        top_k=5,
    )

    assert all(
        evidence.resource_version != "01"
        for evidence in old_version_results.evidences
    )
    assert new_version_results.evidences
    assert new_version_results.evidences[0].resource_version == "02"
    await engine.dispose()
