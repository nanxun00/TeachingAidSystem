"""Tests for public Chunk Set management through Document Service."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import (
    DocumentChunk as PublicDocumentChunk,
    ObjectRef,
    ParsedDocument,
    ResourceRef,
)
from app.core.exceptions import AuthorizationError, ResourceNotFoundError
from app.modules.knowledge_engine.document.processor import (
    ChunkingConfig,
    process_text_resource,
)
from app.modules.knowledge_engine.document.repository import (
    InMemoryDocumentRepository,
)
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)
from app.modules.knowledge_engine.schemas import DocumentChunk


CREATED_AT = datetime(2026, 12, 7, 15, 30, tzinfo=UTC)


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="teacher-1",
        roles=("teacher",),
        permissions=("resource:read", "resource:manage"),
        tenant_id="tenant-1",
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT + timedelta(hours=1),
        request_id="request-chunk-sets",
        session_id=None,
    )


def make_resource() -> ResourceRef:
    return ResourceRef(
        resource_id="resource-chunk-sets",
        resource_version="01",
        course_id="course-2026",
        chapter_id=None,
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/chunk-sets.md",
        ),
        file_name="chunk-sets.md",
        mime_type="text/markdown",
    )


class ManagePolicy:
    def __init__(self) -> None:
        self.allow_read = True
        self.allow_manage = True
        self.manage_calls: list[tuple[str, str]] = []

    async def ensure_can_read(
        self,
        principal: VerifiedUserContext,
        document: ParsedDocument,
    ) -> None:
        if not self.allow_read:
            raise AuthorizationError()

    async def ensure_can_manage_chunk_sets(
        self,
        principal: VerifiedUserContext,
        document: ParsedDocument,
    ) -> None:
        self.manage_calls.append(
            (principal.user_id, document.document_id)
        )
        if not self.allow_manage:
            raise AuthorizationError()


def seed_two_chunk_sets(
    repository: InMemoryDocumentRepository,
):
    resource = make_resource()
    first = process_text_resource(
        resource,
        ("甲" * 180).encode(),
        created_at=CREATED_AT,
        chunking=ChunkingConfig(max_chars=100, overlap_chars=10),
    )
    second = process_text_resource(
        resource,
        ("甲" * 180).encode(),
        created_at=CREATED_AT + timedelta(minutes=1),
        chunking=ChunkingConfig(max_chars=80, overlap_chars=5),
    )
    asyncio.run(repository.save(first, tenant_id="tenant-1"))
    asyncio.run(repository.save(second, tenant_id="tenant-1"))
    return first, second


def make_service(
    repository: InMemoryDocumentRepository,
    policy: ManagePolicy,
) -> DocumentApplicationService:
    return DocumentApplicationService(
        repository=repository,
        access_policy=policy,
        clock=lambda: CREATED_AT,
    )


def test_chunk_set_management_is_authorized_and_versioned() -> None:
    repository = InMemoryDocumentRepository()
    first, second = seed_two_chunk_sets(repository)
    policy = ManagePolicy()
    service = make_service(repository, policy)
    principal = make_principal()
    document_id = first.document.document_id

    async def scenario() -> None:
        sets = await service.list_chunk_sets(
            document_id,
            principal=principal,
        )
        assert [
            (chunk_set.chunk_set_id, chunk_set.status)
            for chunk_set in sets
        ] == [
            (first.chunk_set.chunk_set_id, "READY"),
            (second.chunk_set.chunk_set_id, "READY"),
        ]

        with pytest.raises(ResourceNotFoundError):
            await service.list_chunks(
                document_id,
                page=1,
                page_size=10,
                principal=principal,
            )

        ready_chunks = await service.list_chunk_details(
            document_id,
            page=1,
            page_size=10,
            chunk_set_id=second.chunk_set.chunk_set_id,
            principal=principal,
        )
        assert {
            chunk.chunk_set_id for chunk in ready_chunks.items
        } == {second.chunk_set.chunk_set_id}

        activated_first = await service.activate_chunk_set(
            document_id,
            first.chunk_set.chunk_set_id,
            principal=principal,
        )
        assert activated_first.status == "ACTIVE"

        activated = await service.activate_chunk_set(
            document_id,
            second.chunk_set.chunk_set_id,
            principal=principal,
        )
        assert activated.status == "ACTIVE"
        rolled_back = await service.rollback_chunk_set(
            document_id,
            first.chunk_set.chunk_set_id,
            principal=principal,
        )
        assert rolled_back.status == "ACTIVE"
        assert policy.manage_calls == [
            (principal.user_id, document_id),
            (principal.user_id, document_id),
            (principal.user_id, document_id),
        ]
        policy.allow_manage = False
        with pytest.raises(AuthorizationError):
            await service.activate_chunk_set(
                document_id,
                second.chunk_set.chunk_set_id,
                principal=principal,
            )

        policy.allow_read = False
        with pytest.raises(AuthorizationError):
            await service.list_chunk_sets(
                document_id,
                principal=principal,
            )

    asyncio.run(scenario())


def test_public_list_chunks_hides_a_owned_extensions() -> None:
    repository = InMemoryDocumentRepository()
    first, second = seed_two_chunk_sets(repository)
    service = make_service(repository, ManagePolicy())
    principal = make_principal()
    document_id = first.document.document_id

    asyncio.run(
        service.activate_chunk_set(
            document_id,
            second.chunk_set.chunk_set_id,
            principal=principal,
        )
    )
    public_page = asyncio.run(
        service.list_chunks(
            document_id,
            page=1,
            page_size=10,
            principal=principal,
        )
    )
    assert public_page.items
    assert type(public_page.items[0]) is PublicDocumentChunk
    public_payload = public_page.items[0].model_dump(mode="json", by_alias=True)
    assert "chunkSetId" not in public_payload
    assert "chunkConfigHash" not in public_payload
    assert "sourceReference" not in public_payload

    detailed_page = asyncio.run(
        service.list_chunk_details(
            document_id,
            page=1,
            page_size=10,
            principal=principal,
        )
    )
    assert detailed_page.items
    assert isinstance(detailed_page.items[0], DocumentChunk)
    assert (
        detailed_page.items[0].chunk_set_id
        == second.chunk_set.chunk_set_id
    )
    assert (
        detailed_page.items[0].source_reference.resource_id
        == second.chunk_set.resource_id
    )
