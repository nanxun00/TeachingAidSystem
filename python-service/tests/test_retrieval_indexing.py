"""Tests for Retrieval embeddings and the in-memory dense index."""

import asyncio
from datetime import UTC, datetime
from math import isclose, sqrt

import pytest

from app.contracts.resources import SourceLocator
from app.modules.knowledge_engine.schemas import DocumentChunk
from app.core.exceptions import ConflictError
from app.modules.knowledge_engine.retrieval.embeddings import (
    FakeEmbeddingGateway,
    ModelGatewayEmbeddingGateway,
)
from app.modules.knowledge_engine.retrieval.vector_index import (
    InMemoryVectorIndex,
)


CREATED_AT = datetime(2026, 12, 8, 11, 0, tzinfo=UTC)


def make_chunk(
    chunk_id: str,
    content: str,
    chunk_index: int,
    *,
    chunk_set_id: str = "chunkset-dense",
    chunk_config_hash: str = "config-dense",
    course_id: str = "course-2026",
) -> DocumentChunk:
    return DocumentChunk(
        chunk_id=chunk_id,
        chunk_set_id=chunk_set_id,
        chunk_config_hash=chunk_config_hash,
        document_id="doc-dense",
        resource_id="resource-dense",
        resource_version=1,
        course_id=course_id,
        chapter_id="chapter-dense",
        parent_chunk_id=None,
        chunk_index=chunk_index,
        content=content,
        content_hash=f"sha256:{chunk_id}",
        section_path=["数据结构"],
        source_locator=SourceLocator(
            page_start=chunk_index + 1,
            page_end=chunk_index + 1,
            paragraph_index=chunk_index,
        ),
        chunker_name="text-window",
        chunker_version="1.0.0",
        metadata=None,
        created_at=CREATED_AT,
    )


class FakeModelGateway:
    def __init__(self, vectors: list[list[float]], model: str = "gateway-v2"):
        self.vectors = vectors
        self.model = model

    async def embed(self, texts: tuple[str, ...]):
        return type(
            "EmbeddingResult",
            (),
            {"vectors": self.vectors, "model": self.model},
        )()


def test_fake_embedding_is_deterministic_and_normalized() -> None:
    gateway = FakeEmbeddingGateway(dimension=32)

    async def scenario():
        first = await gateway.embed(
            ("二叉树 的子节点", "二叉树 的子节点")
        )
        second = await gateway.embed(("二叉树 的子节点",))
        return first, second

    first, second = asyncio.run(scenario())

    assert first.model_version == "fake-embedding-v1"
    assert first.dimension == 32
    assert first.vectors[0] == first.vectors[1] == second.vectors[0]
    assert isclose(
        sqrt(sum(value * value for value in first.vectors[0])),
        1.0,
        rel_tol=1e-9,
        abs_tol=1e-9,
    )


def test_model_gateway_adapter_derives_model_version_and_dimension() -> None:
    adapter = ModelGatewayEmbeddingGateway(
        FakeModelGateway([[1.0, 0.0], [0.0, 1.0]])
    )

    result = asyncio.run(adapter.embed(("树", "队列")))

    assert result.model_version == "gateway-v2"
    assert result.dimension == 2
    assert result.vectors == ((1.0, 0.0), (0.0, 1.0))


def test_vector_index_binds_the_chunk_set_and_embedding_descriptor() -> None:
    chunks = (
        make_chunk("chunk-tree", "二叉树的子节点", 0),
        make_chunk("chunk-queue", "队列先进先出", 1),
    )
    gateway = FakeEmbeddingGateway(dimension=64)

    async def scenario():
        index = InMemoryVectorIndex(gateway)
        descriptor = await index.build(chunks)
        return descriptor, await index.search(
            "二叉树子节点",
            course_id="course-2026",
            limit=2,
        )

    descriptor, hits = asyncio.run(scenario())

    assert descriptor.chunk_set_id == "chunkset-dense"
    assert descriptor.chunk_config_hash == "config-dense"
    assert descriptor.embedding_model_version == "fake-embedding-v1"
    assert descriptor.embedding_dimension == 64
    assert descriptor.chunk_count == 2
    assert hits
    assert hits[0].chunk.chunk_id == "chunk-tree"


def test_vector_index_rejects_mixed_chunk_sets() -> None:
    chunks = (
        make_chunk("chunk-one", "树结构", 0),
        make_chunk(
            "chunk-two",
            "队列结构",
            1,
            chunk_set_id="chunkset-other",
        ),
    )

    with pytest.raises(ValueError, match="one Chunk Set"):
        asyncio.run(
            InMemoryVectorIndex(
                FakeEmbeddingGateway(dimension=16)
            ).build(chunks)
        )


def test_vector_index_update_replaces_chunks_and_delete_invalidates_it() -> None:
    async def scenario() -> None:
        index = InMemoryVectorIndex(FakeEmbeddingGateway(dimension=16))
        await index.build(
            (
                make_chunk("chunk-old", "栈结构", 0),
                make_chunk("chunk-keep", "树结构", 1),
            )
        )
        updated = await index.update(
            (make_chunk("chunk-keep", "树结构", 0),)
        )
        hits = await index.search(
            "栈",
            course_id="course-2026",
            limit=5,
        )

        assert updated.chunk_count == 1
        assert all(hit.chunk.chunk_id != "chunk-old" for hit in hits)
        assert await index.validate() is True
        await index.delete()
        assert await index.validate() is False
        with pytest.raises(ConflictError):
            await index.search(
                "树",
                course_id="course-2026",
                limit=5,
            )

    asyncio.run(scenario())
