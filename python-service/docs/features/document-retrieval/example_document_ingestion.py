"""Standalone Document-only ingestion example.

Run from python-service/:
    uv run --locked python docs/features/document-retrieval/example_document_ingestion.py
"""

import asyncio
from datetime import UTC, datetime
import json

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import (
    ObjectRef,
    ParsedDocument,
    ResourceRef,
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


CREATED_AT = datetime(2026, 12, 8, 16, 0, tzinfo=UTC)


class ExampleAccessPolicy:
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


def make_resource() -> ResourceRef:
    return ResourceRef(
        resource_id="resource-document-example",
        resource_version="01",
        course_id="course-document-example",
        chapter_id="chapter-document",
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="example-resources",
            object_key="document/example.md",
        ),
        file_name="example.md",
        mime_type="text/markdown",
    )


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="teacher-example",
        roles=("teacher",),
        permissions=("resource:read", "resource:manage"),
        tenant_id="tenant-example",
        token_issuer="example-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT.replace(year=2027),
        request_id="request-document-example",
        session_id=None,
    )


async def run_example() -> dict[str, object]:
    content = (
        "# Document 示例\n\n"
        "Document 负责解析、清洗、结构化和切分。\n\n"
        "## 切分边界\n\n"
        "每个 Chunk 都保留来源位置。"
    ).encode()
    resource = make_resource()
    reader = MockResourceContentReader.from_resources(
        [(resource, content)]
    )
    service = DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        content_reader=reader,
        access_policy=ExampleAccessPolicy(),
        clock=lambda: CREATED_AT,
    )
    result = await service.ingest_resource(
        resource,
        principal=make_principal(),
    )
    activated = await service.activate_chunk_set(
        result.document.document_id,
        result.chunk_set.chunk_set_id,
        principal=make_principal(),
    )
    section_titles = [
        str(section["title"])
        for section in result.document.sections
        if section.get("title")
    ]
    return {
        "resourceId": result.document.resource_id,
        "resourceVersion": result.document.resource_version,
        "documentId": result.document.document_id,
        "chunkSetId": activated.chunk_set_id,
        "chunkSetStatus": activated.status,
        "chunkCount": len(result.chunks),
        "sectionTitles": section_titles,
        "firstChunkParagraphIndex": (
            result.chunks[0].source_locator.paragraph_index
            if result.chunks
            else None
        ),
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
