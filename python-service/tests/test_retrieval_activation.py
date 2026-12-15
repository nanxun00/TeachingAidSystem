"""Tests for validating hybrid indexes before activating a Chunk Set."""

import asyncio
from datetime import UTC, datetime

import pytest

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import (
    ParsedDocument,
    SourceLocator,
)
from app.modules.knowledge_engine.schemas import (
    DocumentChunk,
    DocumentChunkSet,
)
from app.core.exceptions import ConflictError, ModelUnavailableError
from app.modules.knowledge_engine.retrieval.activation import (
    CourseIndexBuildCoordinator,
    RetrievalIndexBuildCoordinator,
)
from app.modules.knowledge_engine.retrieval.catalog import (
    CourseIndexCatalog,
)
from app.modules.knowledge_engine.retrieval.embeddings import (
    EmbeddingBatch,
    FakeEmbeddingGateway,
)
from app.modules.knowledge_engine.retrieval.index import InMemoryBM25Index
from app.modules.knowledge_engine.retrieval.source import ChunkSetSnapshot
from app.modules.knowledge_engine.retrieval.vector_index import (
    InMemoryVectorIndex,
)


CREATED_AT = datetime(2026, 12, 8, 13, 0, tzinfo=UTC)


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="teacher-1",
        roles=("teacher",),
        permissions=("resource:manage",),
        tenant_id="tenant-a",
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT.replace(year=2027),
        request_id="request-activation",
        session_id=None,
    )


def make_snapshot() -> ChunkSetSnapshot:
    document = ParsedDocument(
        document_id="doc-activation",
        resource_id="resource-activation",
        resource_version=4,
        course_id="course-2026",
        parser_name="text",
        parser_version="1.0.0",
        status="SUCCEEDED",
        title="图论",
        sections=[],
        page_count=2,
        slide_count=None,
        transcript_ref=None,
        created_at=CREATED_AT,
    )
    chunk_set = DocumentChunkSet(
        chunk_set_id="set-ready",
        document_id=document.document_id,
        resource_id=document.resource_id,
        resource_version=document.resource_version,
        course_id=document.course_id,
        chunker_name="text-window",
        chunker_version="1.0.0",
        chunk_config_hash="config-ready",
        status="READY",
        created_at=CREATED_AT,
        activated_at=None,
    )
    chunks = tuple(
        DocumentChunk(
            chunk_id=f"chunk-{index}",
            chunk_set_id=chunk_set.chunk_set_id,
            chunk_config_hash=chunk_set.chunk_config_hash,
            document_id=document.document_id,
            resource_id=document.resource_id,
            resource_version=document.resource_version,
            course_id=document.course_id,
            chapter_id=None,
            parent_chunk_id=None,
            chunk_index=index,
            content=content,
            content_hash=f"sha256:chunk-{index}",
            section_path=["图论"],
            source_locator=SourceLocator(
                page_start=index + 1,
                page_end=index + 1,
                paragraph_index=index,
            ),
            chunker_name="text-window",
            chunker_version="1.0.0",
            metadata=None,
            created_at=CREATED_AT,
        )
        for index, content in enumerate(("图的节点与边", "最短路径算法"))
    )
    return ChunkSetSnapshot(
        document=document,
        chunk_set=chunk_set,
        chunks=chunks,
    )


class RecordingActivator:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    async def activate_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> DocumentChunkSet:
        self.calls.append((document_id, chunk_set_id))
        return make_snapshot().chunk_set.model_copy(
            update={"status": "ACTIVE", "activated_at": CREATED_AT}
        )


class RecordingLifecycle(RecordingActivator):
    def __init__(
        self,
        *,
        previous_active: DocumentChunkSet | None = None,
    ) -> None:
        super().__init__()
        self.previous_active = previous_active
        self.rollback_calls: list[tuple[str, str]] = []

    async def list_chunk_sets(
        self,
        document_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> list[DocumentChunkSet]:
        ready = make_snapshot().chunk_set
        if self.previous_active is None:
            return [ready]
        return [ready, self.previous_active]

    async def rollback_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> DocumentChunkSet:
        self.rollback_calls.append((document_id, chunk_set_id))
        assert self.previous_active is not None
        return self.previous_active.model_copy(
            update={"status": "ACTIVE", "activated_at": CREATED_AT}
        )


class FailingActivationLifecycle(RecordingLifecycle):
    async def activate_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> DocumentChunkSet:
        raise ConflictError("activation failed")


class FailingRollbackLifecycle(RecordingLifecycle):
    async def rollback_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> DocumentChunkSet:
        self.rollback_calls.append((document_id, chunk_set_id))
        raise ConflictError("rollback failed")


class FailingEmbeddingGateway:
    async def embed(self, texts) -> EmbeddingBatch:
        raise ModelUnavailableError()


def make_coordinator(
    embedding_gateway=None,
) -> RetrievalIndexBuildCoordinator:
    return RetrievalIndexBuildCoordinator(
        lexical_index=InMemoryBM25Index(),
        dense_index=InMemoryVectorIndex(
            embedding_gateway or FakeEmbeddingGateway(dimension=32)
        ),
    )


def test_coordinator_activates_the_chunk_set_after_hybrid_validation() -> None:
    coordinator = make_coordinator()
    activator = RecordingActivator()
    snapshot = make_snapshot()

    result = asyncio.run(
        coordinator.build_and_activate(
            snapshot,
            principal=make_principal(),
            activation_service=activator,
        )
    )

    assert activator.calls == [("doc-activation", "set-ready")]
    assert result.chunk_set.status == "ACTIVE"
    assert result.descriptor.chunk_set_id == "set-ready"
    assert result.descriptor.chunk_config_hash == "config-ready"
    assert result.descriptor.embedding_model_version == "fake-embedding-v1"
    assert result.descriptor.embedding_dimension == 32
    assert result.descriptor.chunk_count == 2


def test_coordinator_does_not_activate_when_dense_build_fails() -> None:
    coordinator = make_coordinator(FailingEmbeddingGateway())
    activator = RecordingActivator()

    with pytest.raises(ModelUnavailableError):
        asyncio.run(
            coordinator.build_and_activate(
                make_snapshot(),
                principal=make_principal(),
                activation_service=activator,
            )
        )

    assert activator.calls == []


class WrongSetActivator(RecordingActivator):
    async def activate_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> DocumentChunkSet:
        activated = await super().activate_chunk_set(
            document_id,
            chunk_set_id,
            principal=principal,
        )
        return activated.model_copy(update={"chunk_set_id": "set-other"})


def test_coordinator_rejects_activation_of_a_different_chunk_set() -> None:
    with pytest.raises(ConflictError, match="different Chunk Set"):
        asyncio.run(
            make_coordinator().build_and_activate(
                make_snapshot(),
                principal=make_principal(),
                activation_service=WrongSetActivator(),
            )
        )


def test_coordinator_rejects_snapshot_with_inconsistent_chunk_identity() -> None:
    snapshot = make_snapshot()
    wrong_chunk = snapshot.chunks[0].model_copy(
        update={"course_id": "course-other"}
    )
    invalid_snapshot = ChunkSetSnapshot(
        document=snapshot.document,
        chunk_set=snapshot.chunk_set,
        chunks=(wrong_chunk, *snapshot.chunks[1:]),
    )
    activator = RecordingActivator()

    with pytest.raises(ConflictError, match="snapshot chunk identity"):
        asyncio.run(
            make_coordinator().build_and_activate(
                invalid_snapshot,
                principal=make_principal(),
                activation_service=activator,
            )
        )

    assert activator.calls == []


def make_course_catalog() -> CourseIndexCatalog:
    return CourseIndexCatalog(
        lexical_index_factory=InMemoryBM25Index,
        dense_index_factory=lambda: InMemoryVectorIndex(
            FakeEmbeddingGateway(dimension=32)
        ),
    )


def test_course_coordinator_activates_then_indexes_the_same_chunk_set() -> None:
    catalog = make_course_catalog()
    lifecycle = RecordingLifecycle()
    coordinator = CourseIndexBuildCoordinator(catalog=catalog)

    result = asyncio.run(
        coordinator.build_validate_activate_and_index(
            make_snapshot(),
            principal=make_principal(),
            lifecycle_service=lifecycle,
        )
    )

    assert lifecycle.calls == [
        ("doc-activation", "set-ready")
    ]
    assert result.chunk_set.status == "ACTIVE"
    assert result.descriptor.chunk_set_ids == ("set-ready",)
    descriptor = asyncio.run(catalog.descriptor("course-2026"))
    assert descriptor is not None
    assert descriptor.chunk_set_ids == ("set-ready",)


def test_course_coordinator_does_not_activate_when_index_build_fails() -> None:
    catalog = CourseIndexCatalog(
        lexical_index_factory=InMemoryBM25Index,
        dense_index_factory=lambda: InMemoryVectorIndex(
            FailingEmbeddingGateway()
        ),
    )
    lifecycle = RecordingLifecycle()
    coordinator = CourseIndexBuildCoordinator(catalog=catalog)

    with pytest.raises(ModelUnavailableError):
        asyncio.run(
            coordinator.build_validate_activate_and_index(
                make_snapshot(),
                principal=make_principal(),
                lifecycle_service=lifecycle,
            )
        )

    assert lifecycle.calls == []
    assert asyncio.run(catalog.descriptor("course-2026")) is None


def test_course_coordinator_keeps_catalog_unchanged_when_activation_fails() -> None:
    catalog = make_course_catalog()
    lifecycle = FailingActivationLifecycle()
    coordinator = CourseIndexBuildCoordinator(catalog=catalog)

    with pytest.raises(ConflictError, match="activation failed"):
        asyncio.run(
            coordinator.build_validate_activate_and_index(
                make_snapshot(),
                principal=make_principal(),
                lifecycle_service=lifecycle,
            )
        )

    assert asyncio.run(catalog.descriptor("course-2026")) is None


class FailingCommitCatalog(CourseIndexCatalog):
    async def commit(self, prepared):
        raise ConflictError("catalog commit failed")


def test_course_coordinator_rolls_back_document_when_catalog_commit_fails() -> None:
    previous = make_snapshot().chunk_set.model_copy(
        update={
            "chunk_set_id": "set-previous",
            "chunk_config_hash": "config-previous",
            "status": "ACTIVE",
            "activated_at": CREATED_AT,
        }
    )
    catalog = FailingCommitCatalog(
        lexical_index_factory=InMemoryBM25Index,
        dense_index_factory=lambda: InMemoryVectorIndex(
            FakeEmbeddingGateway(dimension=32)
        ),
    )
    lifecycle = RecordingLifecycle(previous_active=previous)
    coordinator = CourseIndexBuildCoordinator(catalog=catalog)

    with pytest.raises(ConflictError, match="catalog commit failed"):
        asyncio.run(
            coordinator.build_validate_activate_and_index(
                make_snapshot(),
                principal=make_principal(),
                lifecycle_service=lifecycle,
            )
        )

    assert lifecycle.calls == [
        ("doc-activation", "set-ready")
    ]
    assert lifecycle.rollback_calls == [
        ("doc-activation", "set-previous")
    ]


def test_course_coordinator_reports_rollback_failure_after_commit_failure() -> None:
    previous = make_snapshot().chunk_set.model_copy(
        update={
            "chunk_set_id": "set-previous",
            "chunk_config_hash": "config-previous",
            "status": "ACTIVE",
            "activated_at": CREATED_AT,
        }
    )
    catalog = FailingCommitCatalog(
        lexical_index_factory=InMemoryBM25Index,
        dense_index_factory=lambda: InMemoryVectorIndex(
            FakeEmbeddingGateway(dimension=32)
        ),
    )
    lifecycle = FailingRollbackLifecycle(previous_active=previous)
    coordinator = CourseIndexBuildCoordinator(catalog=catalog)

    with pytest.raises(
        ConflictError,
        match="rollback failed",
    ):
        asyncio.run(
            coordinator.build_validate_activate_and_index(
                make_snapshot(),
                principal=make_principal(),
                lifecycle_service=lifecycle,
            )
        )

    assert lifecycle.rollback_calls == [
        ("doc-activation", "set-previous")
    ]
