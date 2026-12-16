"""Tests for authorized Document resource-version lifecycle updates."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Literal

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
from app.modules.knowledge_engine.document.repository import (
    InMemoryDocumentRepository,
)
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)


CREATED_AT = datetime(2026, 12, 8, 15, 0, tzinfo=UTC)


def make_principal(
    *,
    tenant_id: str = "tenant-lifecycle",
) -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="teacher-lifecycle",
        roles=("teacher",),
        permissions=("resource:read", "resource:manage"),
        tenant_id=tenant_id,
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT + timedelta(hours=1),
        request_id="request-lifecycle",
        session_id=None,
    )


def make_resource(version: str) -> ResourceRef:
    return ResourceRef(
        resource_id="resource-lifecycle",
        resource_version=version,
        course_id="course-2026",
        chapter_id=None,
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/lifecycle.md",
        ),
        file_name="lifecycle.md",
        mime_type="text/markdown",
    )


class TogglePolicy:
    def __init__(self) -> None:
        self.allow = True

    async def ensure_can_ingest(
        self,
        principal: VerifiedUserContext,
        resource: ResourceRef,
    ) -> None:
        if not self.allow:
            raise AuthorizationError("lifecycle update denied")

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


def make_service(
    repository: InMemoryDocumentRepository,
    policy: TogglePolicy,
) -> DocumentApplicationService:
    return DocumentApplicationService(
        repository=repository,
        access_policy=policy,
        clock=lambda: CREATED_AT,
    )


def test_activating_new_resource_version_invalidates_old_queries() -> None:
    repository = InMemoryDocumentRepository()
    policy = TogglePolicy()
    service = make_service(repository, policy)
    principal = make_principal()
    old_resource = make_resource("03")
    new_resource = make_resource("04")

    async def scenario() -> None:
        old = await service.ingest(
            old_resource,
            "# 版本\n\n旧正文。".encode(),
            principal=principal,
        )
        new = await service.ingest(
            new_resource,
            "# 版本\n\n新正文。".encode(),
            principal=principal,
        )

        await service.set_resource_version_status(
            new_resource,
            "ACTIVE",
            principal=principal,
        )

        with pytest.raises(ResourceNotFoundError):
            await service.get_document(
                old.document.document_id,
                principal=principal,
            )
        loaded = await service.get_document(
            new.document.document_id,
            principal=principal,
        )
        assert loaded.resource_version == "04"

    asyncio.run(scenario())


def test_lifecycle_update_requires_current_authorization() -> None:
    repository = InMemoryDocumentRepository()
    policy = TogglePolicy()
    service = make_service(repository, policy)
    principal = make_principal()
    resource = make_resource("03")

    async def scenario() -> None:
        result = await service.ingest(
            resource,
            "# 版本\n\n正文。".encode(),
            principal=principal,
        )
        policy.allow = False

        with pytest.raises(AuthorizationError):
            await service.set_resource_version_status(
                resource,
                "REVOKED",
                principal=principal,
            )
        assert await service.get_document(
            result.document.document_id,
            principal=principal,
        )

    asyncio.run(scenario())


@pytest.mark.parametrize("status", ["REVOKED", "DELETED"])
def test_revoked_or_deleted_version_stops_all_document_queries(
    status: Literal["REVOKED", "DELETED"],
) -> None:
    repository = InMemoryDocumentRepository()
    service = make_service(repository, TogglePolicy())
    principal = make_principal()
    resource = make_resource("03")

    async def scenario() -> None:
        result = await service.ingest(
            resource,
            "# 版本\n\n正文。".encode(),
            principal=principal,
        )
        await service.set_resource_version_status(
            resource,
            status,
            principal=principal,
        )

        with pytest.raises(ResourceNotFoundError):
            await service.get_document(
                result.document.document_id,
                principal=principal,
            )
        with pytest.raises(ResourceNotFoundError):
            await service.list_chunks(
                result.document.document_id,
                page=1,
                page_size=10,
                principal=principal,
            )
        with pytest.raises(ResourceNotFoundError):
            await service.list_chunk_sets(
                result.document.document_id,
                principal=principal,
            )

    asyncio.run(scenario())
