"""Document module composition tests."""

import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import create_async_engine

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ObjectRef, ParsedDocument, ResourceRef
from app.core.config import Settings
from app.modules.knowledge_engine.document.composition import (
    build_document_runtime,
)
from app.modules.knowledge_engine.document.parser import ParserRegistry
from app.modules.knowledge_engine.document.repository import (
    InMemoryDocumentRepository,
)
from app.modules.knowledge_engine.document.sqlalchemy_repository import (
    create_document_schema,
)
from app.modules.knowledge_engine.document.task import (
    InMemoryDocumentTaskStore,
)
from app.modules.knowledge_engine.document.text_parser import (
    TextMarkdownParser,
)


CREATED_AT = datetime(2026, 12, 8, 21, 30, tzinfo=UTC)


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="teacher-composition",
        roles=("teacher",),
        permissions=("resource:read", "resource:manage"),
        tenant_id="tenant-composition",
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT + timedelta(hours=1),
        request_id="request-composition",
        session_id=None,
    )


def make_resource() -> ResourceRef:
    return ResourceRef(
        resource_id="resource-composition",
        resource_version="01",
        course_id="course-composition",
        chapter_id=None,
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-composition/document.md",
        ),
        file_name="document.md",
        mime_type="text/markdown",
    )


class AllowPolicy:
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


class StaticReader:
    async def read(self, resource: ResourceRef) -> bytes:
        return "# 组合入口\n\nDocument Service 可以由统一入口构造。".encode()


def make_parser_registry() -> ParserRegistry:
    return ParserRegistry(parsers=(TextMarkdownParser(),))


def test_composition_builds_a_runnable_service() -> None:
    runtime = build_document_runtime(
        Settings(_env_file=None),
        repository=InMemoryDocumentRepository(),
        parser_registry=make_parser_registry(),
        content_reader=StaticReader(),
        access_policy=AllowPolicy(),
        task_store=InMemoryDocumentTaskStore(),
        clock=lambda: CREATED_AT,
    )
    principal = make_principal()

    result = asyncio.run(
        runtime.service.ingest_resource(
            make_resource(),
            principal=principal,
        )
    )
    asyncio.run(
        runtime.service.activate_chunk_set(
            result.document.document_id,
            result.chunk_set.chunk_set_id,
            principal=principal,
        )
    )
    chunks = asyncio.run(
        runtime.service.list_chunks(
            result.document.document_id,
            page=1,
            page_size=10,
            principal=principal,
        )
    )

    assert runtime.engine is None
    assert runtime.owns_engine is False
    assert result.chunk_set.status == "READY"
    assert chunks.total == 1
    assert chunks.items[0].content == (
        "Document Service 可以由统一入口构造。"
    )


def test_composition_creates_sql_repository_and_task_store() -> None:
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:"
    )
    runtime = build_document_runtime(
        Settings(_env_file=None),
        engine=engine,
        parser_registry=make_parser_registry(),
        content_reader=StaticReader(),
        access_policy=AllowPolicy(),
        clock=lambda: CREATED_AT,
    )
    principal = make_principal()

    async def scenario() -> None:
        await create_document_schema(engine)
        accepted = await runtime.service.submit_ingestion(
            make_resource(),
            principal,
            idempotency_key="composition-task",
        )
        task = await runtime.service.get_ingestion_task(
            accepted.task_id,
            principal=principal,
        )
        await runtime.aclose()
        await engine.dispose()

        assert task.resource_ref == make_resource()
        assert task.status == "QUEUED"

    asyncio.run(scenario())

    assert runtime.engine is engine
    assert runtime.owns_engine is False
