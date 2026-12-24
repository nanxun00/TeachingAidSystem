"""Tests for course-level indexes spanning multiple Chunk Sets."""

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
from app.modules.knowledge_engine.retrieval.catalog import (
    CourseIndexCatalog,
)
from app.modules.knowledge_engine.retrieval.embeddings import (
    FakeEmbeddingGateway,
)
from app.modules.knowledge_engine.retrieval.index import InMemoryBM25Index
from app.modules.knowledge_engine.retrieval.service import (
    RetrievalApplicationService,
)
from app.modules.knowledge_engine.retrieval.source import ChunkSetSnapshot
from app.modules.knowledge_engine.retrieval.vector_index import (
    InMemoryVectorIndex,
)


CREATED_AT = datetime(2026, 12, 8, 16, 0, tzinfo=UTC)


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="teacher-1",
        roles=("teacher",),
        permissions=("resource:read",),
        tenant_id="tenant-a",
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT.replace(year=2027),
        request_id="request-catalog",
        session_id=None,
    )


def make_snapshot(
    *,
    document_id: str,
    resource_id: str,
    chunk_set_id: str,
    content: str,
    page: int,
    course_id: str = "course-2026",
    resource_version: str | int = 1,
) -> ChunkSetSnapshot:
    document = ParsedDocument(
        document_id=document_id,
        resource_id=resource_id,
        resource_version=resource_version,
        course_id=course_id,
        parser_name="text",
        parser_version="1.0.0",
        status="SUCCEEDED",
        title=content,
        sections=[],
        page_count=page,
        slide_count=None,
        transcript_ref=None,
        created_at=CREATED_AT,
    )
    chunk_set = DocumentChunkSet(
        chunk_set_id=chunk_set_id,
        document_id=document_id,
        resource_id=resource_id,
        resource_version=resource_version,
        course_id=course_id,
        chunker_name="text-window",
        chunker_version="1.0.0",
        chunk_config_hash=f"config-{chunk_set_id}",
        status="ACTIVE",
        created_at=CREATED_AT,
        activated_at=CREATED_AT,
    )
    chunk = DocumentChunk(
        chunk_id=f"chunk-{chunk_set_id}",
        chunk_set_id=chunk_set_id,
        chunk_config_hash=chunk_set.chunk_config_hash,
        document_id=document_id,
        resource_id=resource_id,
        resource_version=resource_version,
        course_id=course_id,
        chapter_id=f"chapter-{chunk_set_id}",
        parent_chunk_id=None,
        chunk_index=0,
        content=content,
        content_hash=f"sha256:{chunk_set_id}",
        section_path=["课程知识"],
        source_locator=SourceLocator(
            page_start=page,
            page_end=page,
            paragraph_index=0,
        ),
        chunker_name="text-window",
        chunker_version="1.0.0",
        metadata=None,
        created_at=CREATED_AT,
    )
    return ChunkSetSnapshot(
        document=document,
        chunk_set=chunk_set,
        chunks=(chunk,),
    )


class ResourcePolicy:
    def __init__(self, allowed_resource_ids: set[str] | None = None) -> None:
        self.allowed_resource_ids = allowed_resource_ids

    async def ensure_can_search_course(
        self,
        principal: VerifiedUserContext,
        course_id: str,
    ) -> None:
        return None

    async def filter_chunks(
        self,
        principal: VerifiedUserContext,
        course_id: str,
        chunks: tuple[DocumentChunk, ...],
    ) -> tuple[DocumentChunk, ...]:
        if self.allowed_resource_ids is None:
            return chunks
        return tuple(
            chunk
            for chunk in chunks
            if chunk.resource_id in self.allowed_resource_ids
        )


def make_catalog(
    *,
    dimensions: tuple[int, ...] = (64,),
) -> CourseIndexCatalog:
    dimension_iter = iter(dimensions)

    def dense_factory() -> InMemoryVectorIndex:
        try:
            dimension = next(dimension_iter)
        except StopIteration:
            dimension = dimensions[-1]
        return InMemoryVectorIndex(
            FakeEmbeddingGateway(dimension=dimension)
        )

    return CourseIndexCatalog(
        lexical_index_factory=InMemoryBM25Index,
        dense_index_factory=dense_factory,
    )


def make_service(
    catalog: CourseIndexCatalog,
    *,
    policy: ResourcePolicy | None = None,
) -> RetrievalApplicationService:
    return RetrievalApplicationService(
        course_index=catalog,
        access_policy=policy or ResourcePolicy(),
    )


def test_course_catalog_searches_multiple_chunk_sets() -> None:
    catalog = make_catalog()
    service = make_service(catalog)

    async def scenario():
        first = await catalog.upsert(
            make_snapshot(
                document_id="doc-trees",
                resource_id="resource-trees",
                chunk_set_id="set-trees",
                content="二叉树包含子节点",
                page=1,
            )
        )
        second = await catalog.upsert(
            make_snapshot(
                document_id="doc-paths",
                resource_id="resource-paths",
                chunk_set_id="set-paths",
                content="Dijkstra算法求最短路径",
                page=2,
            )
        )
        result = await service.search(
            "二叉树 Dijkstra",
            course_id="course-2026",
            principal=make_principal(),
            top_k=2,
        )
        return first, second, result

    first, second, result = asyncio.run(scenario())

    assert first.chunk_set_ids == ("set-trees",)
    assert second.chunk_set_ids == ("set-paths", "set-trees")
    assert {evidence.resource_id for evidence in result.evidences} == {
        "resource-trees",
        "resource-paths",
    }
    assert result.strategy == "hybrid-rrf-multi-chunkset"

    descriptor = asyncio.run(
        catalog.descriptor("course-2026")
    )
    assert descriptor is not None
    assert descriptor.chunk_set_ids == ("set-paths", "set-trees")
    assert descriptor.chunk_count == 2
    assert descriptor.embedding_model_version == "fake-embedding-v1"
    assert descriptor.embedding_dimension == 64


def test_course_catalog_delete_removes_only_the_requested_chunk_set() -> None:
    catalog = make_catalog()
    service = make_service(catalog)

    async def scenario():
        await catalog.upsert(
            make_snapshot(
                document_id="doc-trees",
                resource_id="resource-trees",
                chunk_set_id="set-trees",
                content="二叉树包含子节点",
                page=1,
            )
        )
        await catalog.upsert(
            make_snapshot(
                document_id="doc-paths",
                resource_id="resource-paths",
                chunk_set_id="set-paths",
                content="Dijkstra算法求最短路径",
                page=2,
            )
        )
        await catalog.delete("set-paths")
        result = await service.search(
            "Dijkstra",
            course_id="course-2026",
            principal=make_principal(),
            top_k=2,
        )
        descriptor = await catalog.descriptor("course-2026")
        await catalog.delete("set-trees")
        return result, descriptor

    result, descriptor = asyncio.run(scenario())

    assert result.evidences == []
    assert descriptor is not None
    assert descriptor.chunk_set_ids == ("set-trees",)


def test_course_catalog_without_indexes_rejects_search() -> None:
    service = make_service(make_catalog())

    with pytest.raises(ConflictError, match="course index is not built"):
        asyncio.run(
            service.search(
                "二叉树",
                course_id="course-2026",
                principal=make_principal(),
            )
        )


def test_course_catalog_applies_resource_authorization_across_sets() -> None:
    catalog = make_catalog()
    service = make_service(
        catalog,
        policy=ResourcePolicy({"resource-paths"}),
    )

    async def scenario():
        await catalog.upsert(
            make_snapshot(
                document_id="doc-trees",
                resource_id="resource-trees",
                chunk_set_id="set-trees",
                content="二叉树包含子节点",
                page=1,
            )
        )
        await catalog.upsert(
            make_snapshot(
                document_id="doc-paths",
                resource_id="resource-paths",
                chunk_set_id="set-paths",
                content="Dijkstra算法求最短路径",
                page=2,
            )
        )
        return await service.search(
            "二叉树 Dijkstra",
            course_id="course-2026",
            principal=make_principal(),
            top_k=2,
        )

    result = asyncio.run(scenario())

    assert [evidence.resource_id for evidence in result.evidences] == [
        "resource-paths"
    ]


def test_course_catalog_rejects_cross_set_embedding_dimension_mismatch() -> None:
    catalog = make_catalog(dimensions=(32, 64))

    async def scenario():
        await catalog.upsert(
            make_snapshot(
                document_id="doc-trees",
                resource_id="resource-trees",
                chunk_set_id="set-trees",
                content="二叉树包含子节点",
                page=1,
            )
        )
        return await catalog.upsert(
            make_snapshot(
                document_id="doc-paths",
                resource_id="resource-paths",
                chunk_set_id="set-paths",
                content="Dijkstra算法求最短路径",
                page=2,
            )
        )

    with pytest.raises(ConflictError, match="embedding dimension"):
        asyncio.run(scenario())


def test_course_catalog_rejects_content_change_for_same_chunk_set() -> None:
    catalog = make_catalog()
    service = make_service(catalog)

    async def scenario():
        await catalog.upsert(
            make_snapshot(
                document_id="doc-trees",
                resource_id="resource-trees",
                chunk_set_id="set-trees",
                content="二叉树包含子节点",
                page=1,
            )
        )
        old_query = await service.search(
            "二叉树",
            course_id="course-2026",
            principal=make_principal(),
        )
        with pytest.raises(ConflictError, match="different content"):
            await catalog.upsert(
                make_snapshot(
                    document_id="doc-trees",
                    resource_id="resource-trees",
                    chunk_set_id="set-trees",
                    content="队列遵循先进先出",
                    page=2,
                )
            )
        return old_query

    old_query = asyncio.run(scenario())

    assert [evidence.chunk_id for evidence in old_query.evidences] == [
        "chunk-set-trees"
    ]


def test_concurrent_identical_catalog_upserts_are_idempotent() -> None:
    catalog = make_catalog()
    snapshot = make_snapshot(
        document_id="doc-trees",
        resource_id="resource-trees",
        chunk_set_id="set-trees",
        content="二叉树包含子节点",
        page=1,
    )

    async def scenario():
        descriptors = await asyncio.gather(
            *(catalog.upsert(snapshot) for _ in range(5))
        )
        return descriptors, await catalog.descriptor("course-2026")

    descriptors, final = asyncio.run(scenario())

    assert all(
        descriptor.index_version == descriptors[0].index_version
        for descriptor in descriptors
    )
    assert final is not None
    assert final.chunk_set_ids == ("set-trees",)


def test_course_catalog_rejects_duplicate_chunk_ids_across_sets() -> None:
    catalog = make_catalog()
    first = make_snapshot(
        document_id="doc-trees",
        resource_id="resource-trees",
        chunk_set_id="set-trees",
        content="二叉树包含子节点",
        page=1,
    )
    second = make_snapshot(
        document_id="doc-other",
        resource_id="resource-other",
        chunk_set_id="set-other",
        content="队列遵循先进先出",
        page=2,
    )
    duplicate_chunk = second.chunks[0].model_copy(
        update={"chunk_id": first.chunks[0].chunk_id}
    )
    second = ChunkSetSnapshot(
        document=second.document,
        chunk_set=second.chunk_set,
        chunks=(duplicate_chunk,),
    )

    async def scenario():
        await catalog.upsert(first)
        await catalog.upsert(second)

    with pytest.raises(ConflictError, match="duplicate chunk ids"):
        asyncio.run(scenario())


def test_course_catalog_keeps_course_descriptors_isolated() -> None:
    catalog = make_catalog()

    async def scenario():
        await catalog.upsert(
            make_snapshot(
                document_id="doc-trees",
                resource_id="resource-trees",
                chunk_set_id="set-trees",
                content="二叉树包含子节点",
                page=1,
                course_id="course-a",
            )
        )
        second_descriptor = await catalog.upsert(
            make_snapshot(
                document_id="doc-paths",
                resource_id="resource-paths",
                chunk_set_id="set-paths",
                content="Dijkstra算法求最短路径",
                page=2,
                course_id="course-b",
            )
        )
        first_descriptor = await catalog.descriptor("course-a")
        return first_descriptor, second_descriptor

    first_descriptor, second_descriptor = asyncio.run(scenario())

    assert first_descriptor is not None
    assert first_descriptor.course_id == "course-a"
    assert first_descriptor.chunk_set_ids == ("set-trees",)
    assert second_descriptor.course_id == "course-b"
    assert second_descriptor.chunk_set_ids == ("set-paths",)


def test_new_resource_version_replaces_old_catalog_entries() -> None:
    catalog = make_catalog()

    async def scenario():
        await catalog.upsert(
            make_snapshot(
                document_id="doc-trees-v1",
                resource_id="resource-trees",
                resource_version=1,
                chunk_set_id="set-trees-v1",
                content="二叉树旧版本",
                page=1,
            )
        )
        await catalog.upsert(
            make_snapshot(
                document_id="doc-trees-v2",
                resource_id="resource-trees",
                resource_version=2,
                chunk_set_id="set-trees-v2",
                content="二叉树新版本",
                page=2,
            )
        )
        after_new_version = await catalog.descriptor("course-2026")
        deleted = await catalog.delete_resource(
            "resource-trees",
            resource_version=2,
            course_id="course-2026",
        )
        descriptor = await catalog.descriptor("course-2026")
        return after_new_version, deleted, descriptor

    after_new_version, deleted, descriptor = asyncio.run(scenario())

    assert after_new_version is not None
    assert after_new_version.chunk_set_ids == ("set-trees-v2",)
    assert deleted == ("set-trees-v2",)
    assert descriptor is None


def test_course_catalog_rebuilds_all_indexes_for_a_course() -> None:
    catalog = make_catalog()
    service = make_service(catalog)

    async def scenario():
        await catalog.upsert(
            make_snapshot(
                document_id="doc-trees",
                resource_id="resource-trees",
                chunk_set_id="set-trees",
                content="二叉树包含子节点",
                page=1,
            )
        )
        await catalog.upsert(
            make_snapshot(
                document_id="doc-paths",
                resource_id="resource-paths",
                chunk_set_id="set-paths",
                content="Dijkstra算法求最短路径",
                page=2,
            )
        )
        before = await catalog.descriptor("course-2026")
        rebuilt = await catalog.rebuild_course("course-2026")
        result = await service.search(
            "二叉树 Dijkstra",
            course_id="course-2026",
            principal=make_principal(),
            top_k=2,
        )
        return before, rebuilt, result

    before, rebuilt, result = asyncio.run(scenario())

    assert before is not None
    assert rebuilt.chunk_set_ids == before.chunk_set_ids
    assert rebuilt.index_version == before.index_version
    assert rebuilt.chunk_count == 2
    assert {evidence.resource_id for evidence in result.evidences} == {
        "resource-trees",
        "resource-paths",
    }


class FailingBuildIndex:
    descriptor = None

    async def build(self, chunks):
        raise ModelUnavailableError()


class BlockingVectorIndex(InMemoryVectorIndex):
    def __init__(
        self,
        entered: asyncio.Event,
        release: asyncio.Event,
    ) -> None:
        super().__init__(FakeEmbeddingGateway(dimension=32))
        self.entered = entered
        self.release = release

    async def build(self, chunks, **kwargs):
        self.entered.set()
        await self.release.wait()
        return await super().build(chunks, **kwargs)


def test_failed_course_rebuild_keeps_existing_indexes_available() -> None:
    dense_build_count = 0

    def dense_factory() -> InMemoryVectorIndex | FailingBuildIndex:
        nonlocal dense_build_count
        dense_build_count += 1
        if dense_build_count == 4:
            return FailingBuildIndex()
        return InMemoryVectorIndex(
            FakeEmbeddingGateway(dimension=32)
        )

    catalog = CourseIndexCatalog(
        lexical_index_factory=InMemoryBM25Index,
        dense_index_factory=dense_factory,
    )
    service = make_service(catalog)

    async def scenario():
        await catalog.upsert(
            make_snapshot(
                document_id="doc-trees",
                resource_id="resource-trees",
                chunk_set_id="set-trees",
                content="二叉树包含子节点",
                page=1,
            )
        )
        await catalog.upsert(
            make_snapshot(
                document_id="doc-paths",
                resource_id="resource-paths",
                chunk_set_id="set-paths",
                content="Dijkstra算法求最短路径",
                page=2,
            )
        )
        before = await catalog.descriptor("course-2026")
        with pytest.raises(ModelUnavailableError):
            await catalog.rebuild_course("course-2026")
        after = await catalog.descriptor("course-2026")
        result = await service.search(
            "二叉树",
            course_id="course-2026",
            principal=make_principal(),
        )
        return before, after, result

    before, after, result = asyncio.run(scenario())

    assert before is not None
    assert after is not None
    assert after.index_version == before.index_version
    assert "resource-trees" in {
        evidence.resource_id
        for evidence in result.evidences
    }


def test_delete_during_rebuild_prevents_stale_publication() -> None:
    entered = asyncio.Event()
    release = asyncio.Event()
    dense_build_count = 0

    def dense_factory():
        nonlocal dense_build_count
        dense_build_count += 1
        if dense_build_count == 2:
            return BlockingVectorIndex(entered, release)
        return InMemoryVectorIndex(
            FakeEmbeddingGateway(dimension=32)
        )

    catalog = CourseIndexCatalog(
        lexical_index_factory=InMemoryBM25Index,
        dense_index_factory=dense_factory,
    )
    snapshot = make_snapshot(
        document_id="doc-trees",
        resource_id="resource-trees",
        chunk_set_id="set-trees",
        content="二叉树包含子节点",
        page=1,
    )

    async def scenario():
        await catalog.upsert(snapshot)
        rebuild = asyncio.create_task(
            catalog.rebuild_course("course-2026")
        )
        await entered.wait()
        await catalog.delete("set-trees")
        release.set()
        with pytest.raises(
            ConflictError,
            match="changed while rebuilding",
        ):
            await rebuild
        return await catalog.descriptor("course-2026")

    assert asyncio.run(scenario()) is None
