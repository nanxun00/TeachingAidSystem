"""Tests for reading authorized resource bytes through a boundary."""

import asyncio
from datetime import UTC, datetime

import pytest

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ObjectRef, ResourceRef
from app.core.exceptions import DependencyUnavailableError
from app.modules.knowledge_engine.document.repository import (
    InMemoryDocumentRepository,
)
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)
from app.modules.knowledge_engine.document.source import (
    ResourceContentReader,
)


CREATED_AT = datetime(2026, 12, 5, 9, 0, tzinfo=UTC)


def make_resource() -> ResourceRef:
    return ResourceRef(
        resource_id="resource-dsa",
        resource_version="03",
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


class FakeResourceContentReader:
    def __init__(self, content: bytes) -> None:
        self.content = content
        self.resources: list[ResourceRef] = []

    async def read(self, resource: ResourceRef) -> bytes:
        self.resources.append(resource)
        return self.content


class AllowAllAccessPolicy:
    async def ensure_can_ingest(
        self,
        principal: VerifiedUserContext,
        resource: ResourceRef,
    ) -> None:
        return None


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="teacher-1",
        roles=("teacher",),
        permissions=("resource:read",),
        tenant_id="tenant-1",
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT.replace(year=2027),
        request_id="request-1",
        session_id=None,
    )


def make_service(
    reader: ResourceContentReader | None,
) -> DocumentApplicationService:
    return DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        content_reader=reader,
        access_policy=AllowAllAccessPolicy(),
        clock=lambda: CREATED_AT,
    )


def test_service_reads_content_through_the_reader_boundary() -> None:
    resource = make_resource()
    reader = FakeResourceContentReader(
        "# 树\n\n树是一种非线性结构。".encode()
    )
    service = make_service(reader)

    result = asyncio.run(
        service.ingest_resource(resource, principal=make_principal())
    )

    assert reader.resources == [resource]
    assert result.document.resource_id == resource.resource_id
    assert result.document.resource_version == resource.resource_version
    assert [chunk.content for chunk in result.chunks] == ["树是一种非线性结构。"]


def test_service_requires_a_content_reader_for_resource_ingestion() -> None:
    service = make_service(None)

    with pytest.raises(DependencyUnavailableError):
        asyncio.run(
            service.ingest_resource(
                make_resource(),
                principal=make_principal(),
            )
        )


def test_reader_dependency_errors_are_not_hidden() -> None:
    class UnavailableReader:
        async def read(self, resource: ResourceRef) -> bytes:
            raise DependencyUnavailableError("object storage unavailable")

    service = make_service(UnavailableReader())

    with pytest.raises(DependencyUnavailableError, match="object storage"):
        asyncio.run(
            service.ingest_resource(
                make_resource(),
                principal=make_principal(),
            )
        )
