"""Tests for the injectable legacy Office conversion boundary."""

import asyncio
from datetime import UTC, datetime, timedelta
from io import BytesIO

import pytest
from docx import Document

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ObjectRef, ResourceRef
from app.core.exceptions import DependencyUnavailableError, ValidationError
from app.modules.knowledge_engine.document.conversion import ConversionResult
from app.modules.knowledge_engine.document.repository import (
    InMemoryDocumentRepository,
)
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)


CREATED_AT = datetime(2026, 12, 6, 13, 0, tzinfo=UTC)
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


class RecordingConverter:
    def __init__(self, result: ConversionResult) -> None:
        self.result = result
        self.calls: list[tuple[ResourceRef, bytes]] = []

    async def convert(
        self,
        resource: ResourceRef,
        content: bytes,
    ) -> ConversionResult:
        self.calls.append((resource, content))
        return self.result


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


def make_legacy_resource() -> ResourceRef:
    return ResourceRef(
        resource_id="legacy-doc",
        resource_version="01",
        course_id="course-2026",
        chapter_id=None,
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/lesson.doc",
        ),
        file_name="lesson.doc",
        mime_type="application/msword",
    )


def make_docx_content() -> bytes:
    document = Document()
    document.add_heading("旧版 Word", level=1)
    document.add_paragraph("转换后的正文。")
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_legacy_document_uses_injected_converter_before_parsing() -> None:
    original = make_legacy_resource()
    converted_content = make_docx_content()
    converted_resource = original.model_copy(
        update={
            "file_name": "lesson.docx",
            "mime_type": DOCX_MIME,
            "object_ref": original.object_ref.model_copy(
                update={"object_key": "course-2026/lesson.docx"}
            ),
        }
    )
    converter = RecordingConverter(
        ConversionResult(
            resource=converted_resource,
            content=converted_content,
        )
    )
    service = DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        access_policy=AllowAllPolicy(),
        converter=converter,
        clock=lambda: CREATED_AT,
    )

    result = asyncio.run(
        service.ingest(
            original,
            b"legacy word bytes",
            principal=make_principal(),
        )
    )

    assert converter.calls == [(original, b"legacy word bytes")]
    assert result.document.parser_name == "docx"
    assert [chunk.content for chunk in result.chunks] == ["转换后的正文。"]


def test_missing_converter_uses_public_validation_error() -> None:
    service = DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        access_policy=AllowAllPolicy(),
        clock=lambda: CREATED_AT,
    )

    with pytest.raises(ValidationError) as caught:
        asyncio.run(
            service.ingest(
                make_legacy_resource(),
                b"legacy word bytes",
                principal=make_principal(),
            )
        )

    assert caught.value.__cause__ is not None
    assert caught.value.__cause__.code == "LEGACY_FORMAT_REQUIRES_CONVERSION"


def test_converter_dependency_failure_is_not_hidden() -> None:
    class UnavailableConverter:
        async def convert(
            self,
            resource: ResourceRef,
            content: bytes,
        ) -> ConversionResult:
            raise DependencyUnavailableError("converter unavailable")

    service = DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        access_policy=AllowAllPolicy(),
        converter=UnavailableConverter(),
        clock=lambda: CREATED_AT,
    )

    with pytest.raises(DependencyUnavailableError, match="converter"):
        asyncio.run(
            service.ingest(
                make_legacy_resource(),
                b"legacy word bytes",
                principal=make_principal(),
            )
        )


def test_converter_cannot_replace_authoritative_resource_identity() -> None:
    original = make_legacy_resource()
    converted_resource = original.model_copy(
        update={
            "resource_id": "different-resource",
            "file_name": "lesson.docx",
            "mime_type": DOCX_MIME,
        }
    )
    converter = RecordingConverter(
        ConversionResult(
            resource=converted_resource,
            content=make_docx_content(),
        )
    )
    service = DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        access_policy=AllowAllPolicy(),
        converter=converter,
        clock=lambda: CREATED_AT,
    )

    with pytest.raises(DependencyUnavailableError, match="identity"):
        asyncio.run(
            service.ingest(
                original,
                b"legacy word bytes",
                principal=make_principal(),
            )
        )
