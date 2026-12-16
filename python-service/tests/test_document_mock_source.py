"""Tests for the reusable Document mock resource provider."""

import asyncio
import base64
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import (
    ObjectRef,
    ParsedDocument,
    ResourceRef,
)
from app.core.exceptions import (
    AuthorizationError,
    ResourceNotFoundError,
)
from app.modules.knowledge_engine.document.mock import (
    MockResourceContentReader,
)
from app.modules.knowledge_engine.document.repository import (
    InMemoryDocumentRepository,
)
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)


CREATED_AT = datetime(2026, 12, 8, 19, 0, tzinfo=UTC)
FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "documents"


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="teacher-mock",
        roles=("teacher",),
        permissions=("resource:read",),
        tenant_id="tenant-mock",
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT + timedelta(hours=1),
        request_id="request-mock",
        session_id=None,
    )


def make_resource(
    *,
    resource_id: str = "resource-mock",
    version: str = "01",
    mime_type: str = "text/markdown",
    file_name: str = "mock.md",
) -> ResourceRef:
    return ResourceRef(
        resource_id=resource_id,
        resource_version=version,
        course_id="course-mock",
        chapter_id=None,
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="mock-bucket",
            object_key=f"mock/{file_name}",
        ),
        file_name=file_name,
        mime_type=mime_type,
    )


class TogglePolicy:
    def __init__(self, *, allowed: bool) -> None:
        self.allowed = allowed

    async def ensure_can_ingest(
        self,
        principal: VerifiedUserContext,
        resource: ResourceRef,
    ) -> None:
        if not self.allowed:
            raise AuthorizationError()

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


def load_fixture(name: str) -> bytes:
    return base64.b64decode(
        (FIXTURE_ROOT / name).read_bytes().strip(),
        validate=True,
    )


def test_mock_reader_supports_document_ingestion() -> None:
    resource = make_resource()
    reader = MockResourceContentReader.from_resources(
        [(resource, "# Mock\n\n可重复的开发资源。".encode())]
    )
    service = DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        access_policy=TogglePolicy(allowed=True),
        content_reader=reader,
        clock=lambda: CREATED_AT,
    )

    result = asyncio.run(
        service.ingest_resource(
            resource,
            principal=make_principal(),
        )
    )

    assert result.document.resource_id == "resource-mock"
    assert result.chunks[0].content == "可重复的开发资源。"
    assert reader.read_calls == 1


def test_mock_reader_reuses_fixed_pdf_and_png_payloads() -> None:
    pdf_resource = make_resource(
        resource_id="resource-pdf",
        mime_type="application/pdf",
        file_name="fixture.pdf",
    )
    png_resource = make_resource(
        resource_id="resource-png",
        mime_type="image/png",
        file_name="fixture.png",
    )
    pdf = load_fixture("synthetic_single_page.pdf.b64")
    png = load_fixture("synthetic_two_pixel.png.b64")
    reader = MockResourceContentReader.from_resources(
        [(pdf_resource, pdf), (png_resource, png)]
    )

    assert asyncio.run(reader.read(pdf_resource)) == pdf
    assert asyncio.run(reader.read(png_resource)) == png


def test_mock_reader_rejects_unknown_resource() -> None:
    reader = MockResourceContentReader.from_resources([])

    with pytest.raises(ResourceNotFoundError, match="mock resource"):
        asyncio.run(reader.read(make_resource()))


def test_authorization_denial_prevents_mock_read() -> None:
    resource = make_resource()
    reader = MockResourceContentReader.from_resources(
        [(resource, b"# Mock\n\nsecret")]
    )
    service = DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        access_policy=TogglePolicy(allowed=False),
        content_reader=reader,
        clock=lambda: CREATED_AT,
    )

    with pytest.raises(AuthorizationError):
        asyncio.run(
            service.ingest_resource(
                resource,
                principal=make_principal(),
            )
        )
    assert reader.read_calls == 0
