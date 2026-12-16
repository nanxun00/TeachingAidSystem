"""Service-level integration tests for non-text document formats."""

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from io import BytesIO

import pytest
from docx import Document
from pptx import Presentation

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ObjectRef, ParsedDocument, ResourceRef
from app.modules.knowledge_engine.document.repository import (
    InMemoryDocumentRepository,
)
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)


CREATED_AT = datetime(2026, 12, 6, 9, 30, tzinfo=UTC)
DOCX_MIME = (
    "application/vnd.openxmlformats-officedocument."
    "wordprocessingml.document"
)
PPTX_MIME = (
    "application/vnd.openxmlformats-officedocument."
    "presentationml.presentation"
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


class MappingReader:
    def __init__(self, content: bytes) -> None:
        self.content = content

    async def read(self, resource: ResourceRef) -> bytes:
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


def make_docx() -> bytes:
    document = Document()
    document.add_heading("Word 章节", level=1)
    document.add_paragraph("Word 正文内容。")
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def make_pptx() -> bytes:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[1])
    slide.shapes.title.text = "PPT 章节"
    slide.placeholders[1].text = "PPT 正文内容。"
    buffer = BytesIO()
    presentation.save(buffer)
    return buffer.getvalue()


def make_resource(
    *,
    resource_id: str,
    file_name: str,
    mime_type: str,
) -> ResourceRef:
    return ResourceRef(
        resource_id=resource_id,
        resource_version="03",
        course_id="course-2026",
        chapter_id="chapter-1",
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key=f"course-2026/{file_name}",
        ),
        file_name=file_name,
        mime_type=mime_type,
    )


@pytest.mark.parametrize(
    (
        "resource_id",
        "file_name",
        "mime_type",
        "content_factory",
        "expected_parser",
        "expected_content",
    ),
    [
        (
            "word-1",
            "lesson.docx",
            DOCX_MIME,
            make_docx,
            "docx",
            "Word 正文内容。",
        ),
        (
            "slides-1",
            "lesson.pptx",
            PPTX_MIME,
            make_pptx,
            "pptx",
            "PPT 正文内容。",
        ),
    ],
)
def test_service_ingests_non_text_formats_end_to_end(
    resource_id: str,
    file_name: str,
    mime_type: str,
    content_factory: Callable[[], bytes],
    expected_parser: str,
    expected_content: str,
) -> None:
    service = DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        content_reader=MappingReader(content_factory()),
        access_policy=AllowAllPolicy(),
        clock=lambda: CREATED_AT,
    )
    resource = make_resource(
        resource_id=resource_id,
        file_name=file_name,
        mime_type=mime_type,
    )

    result = asyncio.run(
        service.ingest_resource(resource, principal=make_principal())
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

    assert document.parser_name == expected_parser
    assert [chunk.content for chunk in chunks.items] == [expected_content]
