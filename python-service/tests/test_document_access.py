"""Tests for resource authorization before document content access."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ObjectRef, ResourceRef
from app.core.exceptions import AuthorizationError
from app.modules.knowledge_engine.document.repository import (
    InMemoryDocumentRepository,
)
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)


CREATED_AT = datetime(2026, 12, 5, 9, 30, tzinfo=UTC)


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


class RecordingPolicy:
    def __init__(self, *, allowed: bool) -> None:
        self.allowed = allowed
        self.calls: list[tuple[str, str, str]] = []

    async def ensure_can_ingest(
        self,
        principal: VerifiedUserContext,
        resource: ResourceRef,
    ) -> None:
        self.calls.append(
            (principal.user_id, resource.resource_id, resource.course_id)
        )
        if not self.allowed:
            raise AuthorizationError()


class RecordingReader:
    def __init__(self) -> None:
        self.calls = 0

    async def read(self, resource: ResourceRef) -> bytes:
        self.calls += 1
        return "# 树\n\n树是一种非线性结构。".encode()


def make_service(
    *,
    policy: RecordingPolicy | None,
    reader: RecordingReader | None,
) -> DocumentApplicationService:
    return DocumentApplicationService(
        repository=InMemoryDocumentRepository(),
        clock=lambda: CREATED_AT,
        content_reader=reader,
        access_policy=policy,
    )


def test_authorized_resource_is_read_and_ingested() -> None:
    policy = RecordingPolicy(allowed=True)
    reader = RecordingReader()
    service = make_service(policy=policy, reader=reader)
    principal = make_principal()
    resource = make_resource()

    result = asyncio.run(
        service.ingest_resource(resource, principal=principal)
    )

    assert policy.calls == [("teacher-1", "resource-dsa", "course-2026")]
    assert reader.calls == 1
    assert result.document.resource_id == "resource-dsa"


def test_denied_resource_is_not_read() -> None:
    policy = RecordingPolicy(allowed=False)
    reader = RecordingReader()
    service = make_service(policy=policy, reader=reader)

    with pytest.raises(AuthorizationError):
        asyncio.run(
            service.ingest_resource(
                make_resource(),
                principal=make_principal(),
            )
        )

    assert reader.calls == 0


def test_direct_bytes_ingestion_requires_resource_authorization() -> None:
    policy = RecordingPolicy(allowed=False)
    service = make_service(policy=policy, reader=None)

    with pytest.raises(AuthorizationError):
        asyncio.run(
            service.ingest(
                make_resource(),
                "# 树\n\n树是一种非线性结构。".encode(),
                principal=make_principal(),
            )
        )

    assert policy.calls == [("teacher-1", "resource-dsa", "course-2026")]


def test_missing_access_policy_denies_resource_access() -> None:
    reader = RecordingReader()
    service = make_service(policy=None, reader=reader)

    with pytest.raises(AuthorizationError):
        asyncio.run(
            service.ingest_resource(
                make_resource(),
                principal=make_principal(),
            )
        )

    assert reader.calls == 0


def test_tenantless_principal_is_rejected_before_direct_ingestion() -> None:
    service = make_service(
        policy=RecordingPolicy(allowed=True),
        reader=None,
    )
    principal = make_principal().model_copy(update={"tenant_id": None})

    with pytest.raises(AuthorizationError):
        asyncio.run(
            service.ingest(
                make_resource(),
                "# 树\n\n正文。".encode(),
                principal=principal,
            )
        )


def test_tenantless_principal_is_rejected_before_reading_resource() -> None:
    reader = RecordingReader()
    service = make_service(
        policy=RecordingPolicy(allowed=True),
        reader=reader,
    )
    principal = make_principal().model_copy(update={"tenant_id": None})

    with pytest.raises(AuthorizationError):
        asyncio.run(
            service.ingest_resource(
                make_resource(),
                principal=principal,
            )
        )

    assert reader.calls == 0
