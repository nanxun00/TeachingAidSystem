"""Tests for authorization on Document read and chunk queries."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ObjectRef, ParsedDocument, ResourceRef
from app.core.exceptions import AuthorizationError
from app.modules.knowledge_engine.document.repository import (
    InMemoryDocumentRepository,
)
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)


CREATED_AT = datetime(2026, 12, 6, 10, 0, tzinfo=UTC)


class QueryPolicy:
    def __init__(self, *, allowed: bool) -> None:
        self.allowed = allowed
        self.read_calls: list[tuple[str, str, str]] = []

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
        self.read_calls.append(
            (
                principal.user_id,
                document.resource_id,
                document.course_id,
            )
        )
        if not self.allowed:
            raise AuthorizationError()

    async def ensure_can_manage_chunk_sets(
        self,
        principal: VerifiedUserContext,
        document: ParsedDocument,
    ) -> None:
        if not self.allowed:
            raise AuthorizationError()


class StaticReader:
    async def read(self, resource: ResourceRef) -> bytes:
        return "# 树\n\n树是一种非线性结构。".encode()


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


def make_service(
    policy: QueryPolicy | None,
    repository: InMemoryDocumentRepository | None = None,
) -> DocumentApplicationService:
    return DocumentApplicationService(
        repository=repository or InMemoryDocumentRepository(),
        content_reader=StaticReader(),
        access_policy=policy,
        clock=lambda: CREATED_AT,
    )


def test_authorized_read_queries_check_the_stored_document() -> None:
    policy = QueryPolicy(allowed=True)
    service = make_service(policy)
    principal = make_principal()
    result = asyncio.run(
        service.ingest_resource(make_resource(), principal=principal)
    )
    asyncio.run(
        service.activate_chunk_set(
            result.document.document_id,
            result.chunk_set.chunk_set_id,
            principal=principal,
        )
    )

    document = asyncio.run(
        service.get_document(
            result.document.document_id,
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
    assert chunks.total == 1
    assert policy.read_calls == [
        ("teacher-1", "resource-dsa", "course-2026"),
        ("teacher-1", "resource-dsa", "course-2026"),
    ]


def test_denied_read_queries_do_not_return_document_content() -> None:
    policy = QueryPolicy(allowed=True)
    service = make_service(policy)
    principal = make_principal()
    result = asyncio.run(
        service.ingest_resource(make_resource(), principal=principal)
    )
    policy.allowed = False

    with pytest.raises(AuthorizationError):
        asyncio.run(
            service.get_document(
                result.document.document_id,
                principal=principal,
            )
        )

    with pytest.raises(AuthorizationError):
        asyncio.run(
            service.list_chunks(
                result.document.document_id,
                page=1,
                page_size=10,
                principal=principal,
            )
        )


def test_missing_policy_denies_read_queries() -> None:
    repository = InMemoryDocumentRepository()
    service = make_service(QueryPolicy(allowed=True), repository)
    principal = make_principal()
    result = asyncio.run(
        service.ingest_resource(make_resource(), principal=principal)
    )
    service = DocumentApplicationService(
        repository=repository,
        access_policy=None,
        clock=lambda: CREATED_AT,
    )

    with pytest.raises(AuthorizationError):
        asyncio.run(
            service.get_document(
                result.document.document_id,
                principal=principal,
            )
        )
