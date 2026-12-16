"""Tests for declared and actual teaching-resource size limits."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ObjectRef, ResourceRef
from app.core.exceptions import ValidationError
from app.modules.knowledge_engine.document.repository import (
    InMemoryDocumentRepository,
)
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)


CREATED_AT = datetime(2026, 12, 5, 10, 0, tzinfo=UTC)


class AllowAllPolicy:
    async def ensure_can_ingest(
        self,
        principal: VerifiedUserContext,
        resource: ResourceRef,
    ) -> None:
        return None


class RecordingReader:
    def __init__(self, content: bytes) -> None:
        self.content = content
        self.calls = 0

    async def read(self, resource: ResourceRef) -> bytes:
        self.calls += 1
        return self.content


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="teacher-1",
        roles=("teacher",),
        permissions=("resource:read",),
        tenant_id="tenant-1",
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT + timedelta(hours=1),
        request_id="request-1",
        session_id=None,
    )


def make_resource(*, size_bytes: int | None) -> ResourceRef:
    return ResourceRef(
        resource_id="resource-dsa",
        resource_version="03",
        course_id="course-2026",
        chapter_id="chapter-trees",
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/trees.md",
            size_bytes=size_bytes,
        ),
        file_name="trees.md",
        mime_type="text/markdown",
    )


def make_service(
    reader: RecordingReader,
    *,
    max_content_bytes: int,
) -> DocumentApplicationService:
    return DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        clock=lambda: CREATED_AT,
        content_reader=reader,
        access_policy=AllowAllPolicy(),
        max_content_bytes=max_content_bytes,
    )


def test_declared_size_is_rejected_before_reading_content() -> None:
    reader = RecordingReader(b"# small")
    service = make_service(reader, max_content_bytes=100)

    with pytest.raises(ValidationError, match="size"):
        asyncio.run(
            service.ingest_resource(
                make_resource(size_bytes=101),
                principal=make_principal(),
            )
        )

    assert reader.calls == 0


def test_actual_size_is_rejected_after_reading_content() -> None:
    reader = RecordingReader(b"x" * 101)
    service = make_service(reader, max_content_bytes=100)

    with pytest.raises(ValidationError, match="size"):
        asyncio.run(
            service.ingest_resource(
                make_resource(size_bytes=None),
                principal=make_principal(),
            )
        )

    assert reader.calls == 1


def test_document_at_the_limit_is_accepted() -> None:
    content = "# 树\n\n树是一种非线性结构。".encode()
    reader = RecordingReader(content)
    service = make_service(reader, max_content_bytes=len(content))

    result = asyncio.run(
        service.ingest_resource(
            make_resource(size_bytes=len(content)),
            principal=make_principal(),
        )
    )

    assert result.document.status == "SUCCEEDED"


def test_non_positive_limit_is_rejected() -> None:
    with pytest.raises(ValueError, match="max_content_bytes"):
        make_service(
            RecordingReader(b"# small"),
            max_content_bytes=0,
        )
