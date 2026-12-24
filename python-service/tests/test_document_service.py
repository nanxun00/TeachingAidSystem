"""Tests for the internal Document application service."""

import asyncio
from datetime import UTC, datetime

import pytest

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ObjectRef, ParsedDocument, ResourceRef
from app.core.exceptions import ResourceNotFoundError, ValidationError
from app.modules.knowledge_engine.document.repository import (
    InMemoryDocumentRepository,
)
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)


CREATED_AT = datetime(2026, 12, 4, 8, 30, tzinfo=UTC)


def make_resource(version: str | int = 3) -> ResourceRef:
    return ResourceRef(
        resource_id="resource-dsa",
        resource_version=version,
        course_id="course-2026",
        chapter_id="chapter-trees",
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/trees.md",
        ),
        file_name="trees.md",
        mime_type="text/markdown",
    )


class AllowAllPolicy:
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


def make_principal(
    tenant_id: str = "tenant-1",
) -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="teacher-1",
        roles=("teacher",),
        permissions=("resource:read",),
        tenant_id=tenant_id,
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT.replace(year=2027),
        request_id="request-1",
        session_id=None,
    )


def make_service() -> DocumentApplicationService:
    return DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        access_policy=AllowAllPolicy(),
        clock=lambda: CREATED_AT,
    )


def test_service_runs_the_complete_minimal_ingestion_flow() -> None:
    service = make_service()
    resource = make_resource(version="03")

    result = asyncio.run(
        service.ingest(
            resource,
            "# 树\n\n树是一种非线性结构。".encode(),
            principal=make_principal(),
        )
    )

    principal = make_principal()
    document = asyncio.run(
        service.get_document(
            result.document.document_id,
            principal=principal,
        )
    )
    asyncio.run(
        service.activate_chunk_set(
            result.document.document_id,
            result.chunk_set.chunk_set_id,
            principal=principal,
        )
    )
    chunks = asyncio.run(
        service.list_chunks(
            result.document.document_id,
            page=1,
            page_size=10,
            principal=principal,
        )
    )

    assert document.resource_version == "03"
    assert document.status == "SUCCEEDED"
    assert [chunk.content for chunk in chunks.items] == ["树是一种非线性结构。"]
    assert chunks.total == 1
    assert chunks.has_next is False


def test_service_reuses_the_first_result_for_repeated_ingestion() -> None:
    repository = InMemoryDocumentRepository()
    times = iter(
        [
            CREATED_AT,
            CREATED_AT.replace(minute=35),
        ]
    )
    service = DocumentApplicationService(
        repository=repository,
        access_policy=AllowAllPolicy(),
        clock=lambda: next(times),
    )
    resource = make_resource()
    content = "# 图\n\n图的边可以带权值。".encode()

    principal = make_principal()
    first = asyncio.run(
        service.ingest(resource, content, principal=principal)
    )
    repeated = asyncio.run(
        service.ingest(resource, content, principal=principal)
    )

    assert repeated.document.document_id == first.document.document_id
    assert repeated.document.created_at == CREATED_AT
    assert repeated.chunks[0].chunk_id == first.chunks[0].chunk_id


def test_service_reports_missing_document() -> None:
    service = make_service()
    principal = make_principal()

    with pytest.raises(ResourceNotFoundError):
        asyncio.run(
            service.get_document("doc-missing", principal=principal)
        )

    with pytest.raises(ResourceNotFoundError):
        asyncio.run(
            service.list_chunks(
                "doc-missing",
                page=1,
                page_size=10,
                principal=principal,
            )
        )


def test_service_does_not_leak_document_across_tenants() -> None:
    service = make_service()
    result = asyncio.run(
        service.ingest(
            make_resource(),
            "# 树\n\n树是一种非线性结构。".encode(),
            principal=make_principal("tenant-a"),
        )
    )
    other_tenant = make_principal("tenant-b")

    with pytest.raises(ResourceNotFoundError):
        asyncio.run(
            service.get_document(
                result.document.document_id,
                principal=other_tenant,
            )
        )
    with pytest.raises(ResourceNotFoundError):
        asyncio.run(
            service.list_chunks(
                result.document.document_id,
                page=1,
                page_size=10,
                principal=other_tenant,
            )
        )


@pytest.mark.parametrize(
    ("page", "page_size"),
    [(0, 10), (1, 0)],
)
def test_invalid_pagination_uses_public_validation_error(
    page: int,
    page_size: int,
) -> None:
    service = make_service()
    principal = make_principal()
    result = asyncio.run(
        service.ingest(
            make_resource(),
            "# 树\n\n树是一种非线性结构。".encode(),
            principal=principal,
        )
    )

    with pytest.raises(ValidationError):
        asyncio.run(
            service.list_chunks(
                result.document.document_id,
                page=page,
                page_size=page_size,
                principal=principal,
            )
        )
