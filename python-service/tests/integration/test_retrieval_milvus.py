"""Real Milvus integration tests enabled by TEST_MILVUS_URI."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
import os
from pathlib import Path
from uuid import uuid4

import pytest
from dotenv import dotenv_values

from app.contracts.resources import ParsedDocument, SourceLocator
from app.modules.knowledge_engine.retrieval.embeddings import (
    FakeEmbeddingGateway,
)
from app.modules.knowledge_engine.retrieval.milvus import (
    MilvusIndexPublisher,
)
from app.modules.knowledge_engine.retrieval.milvus_pymilvus import (
    PyMilvusClient,
)
from app.modules.knowledge_engine.retrieval.milvus_vector_index import (
    MilvusVectorIndex,
)
from app.modules.knowledge_engine.retrieval.source import ChunkSetSnapshot
from app.modules.knowledge_engine.schemas import (
    DocumentChunk,
    DocumentChunkSet,
)


SERVICE_ROOT = Path(__file__).parents[2]
_DOTENV = dotenv_values(SERVICE_ROOT / ".env")


def _setting(name: str) -> str:
    return (
        os.getenv(f"TEST_{name}", "").strip()
        or os.getenv(name, "").strip()
        or str(_DOTENV.get(name, "")).strip()
    )


_MILVUS_URI = _setting("MILVUS_URI")

pytestmark = pytest.mark.skipif(
    not _MILVUS_URI,
    reason="Milvus URI is not configured",
)

CREATED_AT = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)
DIMENSION = 32


def make_snapshot() -> ChunkSetSnapshot:
    document = ParsedDocument(
        resource_id="resource-milvus-it",
        resource_version="1",
        document_id="doc-milvus-it",
        course_id="course-milvus-it",
        parser_name="text",
        parser_version="1.0.0",
        status="SUCCEEDED",
        title="Milvus 集成测试",
        sections=[],
        page_count=1,
        slide_count=None,
        transcript_ref=None,
        created_at=CREATED_AT,
    )
    chunk_set = DocumentChunkSet(
        resource_id=document.resource_id,
        resource_version=document.resource_version,
        document_id=document.document_id,
        course_id=document.course_id,
        chunk_set_id="set-milvus-it",
        chunker_name="text-window",
        chunker_version="1.0.0",
        chunk_config_hash="config-milvus-it",
        status="ACTIVE",
        created_at=CREATED_AT,
        activated_at=CREATED_AT,
    )
    chunks = (
        DocumentChunk(
            resource_id=document.resource_id,
            resource_version=document.resource_version,
            document_id=document.document_id,
            course_id=document.course_id,
            chapter_id="chapter-trees",
            chunk_set_id=chunk_set.chunk_set_id,
            chunk_config_hash=chunk_set.chunk_config_hash,
            chunk_id="chunk-tree",
            parent_chunk_id=None,
            chunk_index=0,
            content="二叉树每个节点最多有两个子节点。",
            content_hash="sha256:chunk-tree",
            section_path=["数据结构", "树"],
            source_locator=SourceLocator(
                page_start=1,
                page_end=1,
                paragraph_index=0,
            ),
            chunker_name=chunk_set.chunker_name,
            chunker_version=chunk_set.chunker_version,
            metadata=None,
            created_at=CREATED_AT,
        ),
        DocumentChunk(
            resource_id=document.resource_id,
            resource_version=document.resource_version,
            document_id=document.document_id,
            course_id=document.course_id,
            chapter_id="chapter-trees",
            chunk_set_id=chunk_set.chunk_set_id,
            chunk_config_hash=chunk_set.chunk_config_hash,
            chunk_id="chunk-balanced",
            parent_chunk_id=None,
            chunk_index=1,
            content="平衡二叉树左右子树高度差不超过一。",
            content_hash="sha256:chunk-balanced",
            section_path=["数据结构", "树"],
            source_locator=SourceLocator(
                page_start=1,
                page_end=1,
                paragraph_index=1,
            ),
            chunker_name=chunk_set.chunker_name,
            chunker_version=chunk_set.chunker_version,
            metadata=None,
            created_at=CREATED_AT,
        ),
    )
    return ChunkSetSnapshot(
        document=document,
        chunk_set=chunk_set,
        chunks=chunks,
    )


def connect_client() -> PyMilvusClient:
    return PyMilvusClient.connect(
        uri=_MILVUS_URI,
        user=_setting("MILVUS_USER"),
        password=_setting("MILVUS_PASSWORD"),
        db_name=_setting("MILVUS_DATABASE"),
        timeout=30.0,
        index_type="HNSW",
        metric_type="COSINE",
    )


def test_real_milvus_staging_alias_promote_and_rollback() -> None:
    suffix = uuid4().hex[:12]
    alias = f"milvus_it_{suffix}_active"
    active = f"milvus_it_{suffix}_v1"
    staging = f"milvus_it_{suffix}_v2"
    snapshot = make_snapshot()

    async def scenario():
        client = connect_client()
        publisher = MilvusIndexPublisher(
            client=client,
            embedding_gateway=FakeEmbeddingGateway(dimension=DIMENSION),
        )
        try:
            await client.create_collection(active, dimension=DIMENSION)
            await client.switch_alias(alias, active)
            staged = await publisher.stage(
                snapshot,
                alias=alias,
                collection_name=staging,
            )
            before = await client.resolve_alias(alias)
            previous = await publisher.promote(staged)
            after = await client.resolve_alias(alias)
            records = await client.fetch_records(staging)
            await publisher.rollback(
                alias=alias,
                previous_collection=previous,
            )
            rolled_back = await client.resolve_alias(alias)
            await publisher.delete(staging, alias=alias)
            return before, after, rolled_back, staged, records
        finally:
            if await client.resolve_alias(alias) is not None:
                await client.switch_alias(alias, None)
            await client.drop_collection(staging)
            await client.drop_collection(active)
            await client.close()

    before, after, rolled_back, staged, records = asyncio.run(scenario())

    assert before == active
    assert after == staging
    assert rolled_back == active
    assert staged.chunk_count == 2
    assert {record.chunk_id for record in records} == {
        "chunk-tree",
        "chunk-balanced",
    }
    assert all(record.chunk is not None for record in records)


def test_real_milvus_vector_index_builds_searches_and_deletes() -> None:
    suffix = uuid4().hex[:12]
    snapshot = make_snapshot()

    async def scenario():
        client = connect_client()
        index = MilvusVectorIndex(
            client=client,
            embedding_gateway=FakeEmbeddingGateway(dimension=DIMENSION),
            collection_prefix=f"milvus_it_{suffix}",
        )
        try:
            descriptor = await index.build(snapshot.chunks)
            valid = await index.validate()
            hits = await index.search(
                "二叉树子节点",
                course_id="course-milvus-it",
                limit=2,
            )
            await index.delete()
            valid_after_delete = await index.validate()
            return descriptor, valid, hits, valid_after_delete
        finally:
            await index.delete()
            await client.close()

    descriptor, valid, hits, valid_after_delete = asyncio.run(scenario())

    assert descriptor.chunk_count == 2
    assert valid is True
    assert valid_after_delete is False
    assert hits
    assert all(hit.chunk.course_id == "course-milvus-it" for hit in hits)
