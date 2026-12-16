"""Tests for mapping document processing failures to public errors."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ObjectRef, ResourceRef
from app.core.exceptions import ValidationError
from app.modules.knowledge_engine.document.errors import (
    DocumentProcessingError,
)
from app.modules.knowledge_engine.document.repository import (
    InMemoryDocumentRepository,
)
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)


CREATED_AT = datetime(2026, 12, 6, 14, 0, tzinfo=UTC)
DOCX_MIME = (
    "application/vnd.openxmlformats-officedocument."
    "wordprocessingml.document"
)


class AllowAllPolicy:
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
        expires_at=CREATED_AT + timedelta(hours=1),
        request_id="request-1",
        session_id=None,
    )


def make_resource(file_name: str, mime_type: str) -> ResourceRef:
    return ResourceRef(
        resource_id=f"resource-{file_name}",
        resource_version=1,
        course_id="course-2026",
        chapter_id=None,
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key=f"course-2026/{file_name}",
        ),
        file_name=file_name,
        mime_type=mime_type,
    )


@pytest.mark.parametrize(
    ("file_name", "mime_type", "content", "expected_code"),
    [
        ("empty.md", "text/markdown", b"", "EMPTY_DOCUMENT"),
        ("bad.md", "text/markdown", b"\xff", "INVALID_ENCODING"),
        (
            "unknown.bin",
            "application/octet-stream",
            b"unknown",
            "UNSUPPORTED_MEDIA_TYPE",
        ),
        (
            "legacy.doc",
            "application/msword",
            b"legacy",
            "LEGACY_FORMAT_REQUIRES_CONVERSION",
        ),
        ("broken.docx", DOCX_MIME, b"not docx", "PARSE_FAILED"),
    ],
)
def test_document_processing_failures_use_public_validation_error(
    file_name: str,
    mime_type: str,
    content: bytes,
    expected_code: str,
) -> None:
    service = DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        access_policy=AllowAllPolicy(),
        clock=lambda: CREATED_AT,
    )

    with pytest.raises(ValidationError) as caught:
        asyncio.run(
            service.ingest(
                make_resource(file_name, mime_type),
                content,
                principal=make_principal(),
            )
        )

    assert isinstance(caught.value.__cause__, DocumentProcessingError)
    assert caught.value.__cause__.code == expected_code
