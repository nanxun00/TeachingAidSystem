"""Tests for Retrieval-side resource invalidation and Chunk Set restoration."""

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
from app.modules.knowledge_engine.retrieval.catalog import CourseIndexCatalog
from app.modules.knowledge_engine.retrieval.embeddings import (
    FakeEmbeddingGateway,
)
from app.modules.knowledge_engine.retrieval.index import InMemoryBM25Index
from app.modules.knowledge_engine.retrieval.lifecycle import (
    RetrievalIndexLifecycleService,
)
from app.modules.knowledge_engine.retrieval.source import ChunkSetSnapshot
from app.modules.knowledge_engine.retrieval.vector_index import (
    InMemoryVectorIndex,
)


CREATED_AT = datetime(2026, 12, 11, 16, 0, tzinfo=UTC)


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="teacher-lifecycle",
        roles=("teacher",),
        permissions=("resource:read", "resource:manage"),
        tenant_id="tenant-lifecycle",
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT.replace(year=2027),
        request_id="request-lifecycle",
        session_id=None,
    )


def make_snapshot(
    *,
    chunk_set_id: str,
    resource_version: str | int,
    content: str,
    course_id: str = "course-2026",
    resource_id: str = "resource-trees",
) -> ChunkSetSnapshot:
    document = ParsedDocument(
        resource_id=resource_id,
        resource_version=resource_version,
        document_id=f"doc-{chunk_set_id}",
        course_id=course_id,
        parser_name="text",
        parser_version="1.0.0",
        status="SUCCEEDED",
        title=content,
        sections=[],
        page_count=1,
        slide_count=None,
        transcript_ref=None,
        created_at=CREATED_AT,
    )
    chunk_set = DocumentChunkSet(
        resource_id=resource_id,
        resource_version=resource_version,
        document_id=document.document_id,
        course_id=course_id,
        chunk_set_id=chunk_set_id,
        chunker_name="text-window",
        chunker_version="1.0.0",
        chunk_config_hash=f"config-{chunk_set_id}",
        status="ACTIVE",
        created_at=CREATED_AT,
        activated_at=CREATED_AT,
    )
    chunk = DocumentChunk(
        resource_id=resource_id,
        resource_version=resource_version,
        document_id=document.document_id,
        course_id=course_id,
        chapter_id="chapter-lifecycle",
        chunk_set_id=chunk_set_id,
        chunk_config_hash=chunk_set.chunk_config_hash,
        chunk_id=f"chunk-{chunk_set_id}",
        parent_chunk_id=None,
        chunk_index=0,
        content=content,
        content_hash=f"sha256:{chunk_set_id}",
        section_path=["生命周期"],
        source_locator=SourceLocator(
            page_start=1,
            page_end=1,
            paragraph_index=0,
        ),
        chunker_name=chunk_set.chunker_name,
        chunker_version=chunk_set.chunker_version,
        metadata=None,
        created_at=CREATED_AT,
    )
    return ChunkSetSnapshot(
        document=document,
        chunk_set=chunk_set,
        chunks=(chunk,),
    )


class SequenceLoader:
    def __init__(self, snapshots: tuple[ChunkSetSnapshot, ...]) -> None:
        self.snapshots = snapshots
        self.calls: list[tuple[str, str]] = []

    async def load_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> ChunkSetSnapshot:
        self.calls.append((document_id, chunk_set_id))
        return next(
            snapshot
            for snapshot in self.snapshots
            if snapshot.document.document_id == document_id
            and snapshot.chunk_set.chunk_set_id == chunk_set_id
        )


def make_catalog() -> CourseIndexCatalog:
    return CourseIndexCatalog(
        lexical_index_factory=InMemoryBM25Index,
        dense_index_factory=lambda: InMemoryVectorIndex(
            FakeEmbeddingGateway(dimension=32)
        ),
    )


def test_revoked_resource_version_removes_only_matching_indexes() -> None:
    old = make_snapshot(
        chunk_set_id="set-old",
        resource_version="03",
        content="二叉树旧版本",
    )
    current = make_snapshot(
        chunk_set_id="set-current",
        resource_version="04",
        content="二叉树新版本",
    )
    other_course = make_snapshot(
        chunk_set_id="set-other-course",
        resource_version="03",
        content="队列其他课程",
        course_id="course-other",
    )

    async def scenario():
        catalog = make_catalog()
        await catalog.upsert(other_course)
        await catalog.upsert(old)
        await catalog.upsert(current)
        lifecycle = RetrievalIndexLifecycleService(catalog=catalog)
        removed = await lifecycle.apply_resource_status(
            resource_id="resource-trees",
            resource_version="04",
            status="REVOKED",
            course_id="course-2026",
        )
        repeated = await lifecycle.apply_resource_status(
            resource_id="resource-trees",
            resource_version="04",
            status="REVOKED",
            course_id="course-2026",
        )
        descriptor = await catalog.descriptor("course-2026")
        other_descriptor = await catalog.descriptor("course-other")
        return removed, repeated, descriptor, other_descriptor

    removed, repeated, descriptor, other_descriptor = asyncio.run(scenario())

    assert removed == ("set-current",)
    assert repeated == ()
    assert descriptor is None
    assert other_descriptor is not None
    assert other_descriptor.chunk_set_ids == ("set-other-course",)


def test_active_status_is_rejected_without_snapshot_publication() -> None:
    async def scenario():
        catalog = make_catalog()
        snapshot = make_snapshot(
            chunk_set_id="set-current",
            resource_version="04",
            content="二叉树新版本",
        )
        await catalog.upsert(snapshot)
        lifecycle = RetrievalIndexLifecycleService(catalog=catalog)
        with pytest.raises(
            ValueError,
            match="ACTIVE requires index publication",
        ):
            await lifecycle.apply_resource_status(
                resource_id="resource-trees",
                resource_version="04",
                status="ACTIVE",
                course_id="course-2026",
            )
        return await catalog.descriptor("course-2026")

    descriptor = asyncio.run(scenario())
    assert descriptor is not None
    assert descriptor.chunk_set_ids == ("set-current",)


def test_restore_chunk_set_builds_index_from_document_public_loader() -> None:
    current = make_snapshot(
        chunk_set_id="set-current",
        resource_version="04",
        content="二叉树新版本",
    )
    previous = make_snapshot(
        chunk_set_id="set-previous",
        resource_version="04",
        content="二叉树上一份切分",
    )
    loader = SequenceLoader((current, previous))

    async def scenario():
        catalog = make_catalog()
        await catalog.upsert(current)
        lifecycle = RetrievalIndexLifecycleService(
            catalog=catalog,
            snapshot_loader=loader,
        )
        descriptor = await lifecycle.restore_chunk_set(
            previous.document.document_id,
            previous.chunk_set.chunk_set_id,
            principal=make_principal(),
        )
        return descriptor

    descriptor = asyncio.run(scenario())

    assert loader.calls == [
        ("doc-set-previous", "set-previous")
    ]
    assert descriptor.chunk_set_ids == ("set-previous",)
