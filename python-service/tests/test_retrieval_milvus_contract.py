"""Contract tests for Milvus staging and alias lifecycle behavior."""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from app.contracts.resources import (
    ParsedDocument,
    SourceLocator,
)
from app.modules.knowledge_engine.schemas import (
    DocumentChunk,
    DocumentChunkSet,
)
from app.core.exceptions import ConflictError
from app.modules.knowledge_engine.retrieval.embeddings import (
    FakeEmbeddingGateway,
)
from app.modules.knowledge_engine.retrieval.milvus import (
    MilvusIndexPublisher,
    MilvusVectorRecord,
)
from app.modules.knowledge_engine.retrieval.source import ChunkSetSnapshot


CREATED_AT = datetime(2026, 12, 13, 10, 0, tzinfo=UTC)
ALIAS = "course-retrieval-active"
ACTIVE_COLLECTION = "set-v1-active"
STAGING_COLLECTION = "set-v2-staging"


def make_snapshot() -> ChunkSetSnapshot:
    document = ParsedDocument(
        resource_id="resource-milvus",
        resource_version="02",
        document_id="doc-milvus",
        course_id="course-milvus",
        parser_name="text",
        parser_version="1.0.0",
        status="SUCCEEDED",
        title="数据结构",
        sections=[],
        page_count=2,
        slide_count=None,
        transcript_ref=None,
        created_at=CREATED_AT,
    )
    chunk_set = DocumentChunkSet(
        resource_id=document.resource_id,
        resource_version=document.resource_version,
        document_id=document.document_id,
        course_id=document.course_id,
        chunk_set_id="set-v2",
        chunker_name="text-window",
        chunker_version="1.0.0",
        chunk_config_hash="config-v2",
        status="ACTIVE",
        created_at=CREATED_AT,
        activated_at=CREATED_AT,
    )
    chunks = tuple(
        DocumentChunk(
            resource_id=document.resource_id,
            resource_version=document.resource_version,
            document_id=document.document_id,
            course_id=document.course_id,
            chapter_id="chapter-trees",
            chunk_set_id=chunk_set.chunk_set_id,
            chunk_config_hash=chunk_set.chunk_config_hash,
            chunk_id=f"chunk-{index}",
            parent_chunk_id=None,
            chunk_index=index,
            content=content,
            content_hash=f"sha256:chunk-{index}",
            section_path=["数据结构", "树"],
            source_locator=SourceLocator(
                page_start=index + 1,
                page_end=index + 1,
                paragraph_index=index,
            ),
            chunker_name=chunk_set.chunker_name,
            chunker_version=chunk_set.chunker_version,
            metadata=None,
            created_at=CREATED_AT,
        )
        for index, content in enumerate(
            ("二叉树包含子节点", "平衡树保持高度平衡")
        )
    )
    return ChunkSetSnapshot(
        document=document,
        chunk_set=chunk_set,
        chunks=chunks,
    )


class FakeMilvusClient:
    def __init__(self) -> None:
        self.collections: dict[
            str,
            tuple[MilvusVectorRecord, ...],
        ] = {}
        self.dimensions: dict[str, int] = {}
        self.aliases: dict[str, str] = {}

    async def create_collection(
        self,
        collection_name: str,
        *,
        dimension: int,
    ) -> None:
        if collection_name in self.collections:
            raise ConflictError("collection exists")
        self.collections[collection_name] = ()
        self.dimensions[collection_name] = dimension

    async def upsert_records(
        self,
        collection_name: str,
        records: tuple[MilvusVectorRecord, ...],
    ) -> None:
        if collection_name not in self.collections:
            raise ConflictError("collection not found")
        self.collections[collection_name] = records

    async def fetch_records(
        self,
        collection_name: str,
    ) -> tuple[MilvusVectorRecord, ...]:
        return self.collections.get(collection_name, ())

    async def resolve_alias(self, alias: str) -> str | None:
        return self.aliases.get(alias)

    async def switch_alias(
        self,
        alias: str,
        collection_name: str | None,
    ) -> None:
        if collection_name is None:
            self.aliases.pop(alias, None)
            return
        if collection_name not in self.collections:
            raise ConflictError("collection not found")
        self.aliases[alias] = collection_name

    async def drop_collection(self, collection_name: str) -> None:
        self.collections.pop(collection_name, None)
        self.dimensions.pop(collection_name, None)
        for alias, target in tuple(self.aliases.items()):
            if target == collection_name:
                self.aliases.pop(alias, None)

    def replace_records(
        self,
        collection_name: str,
        records: tuple[MilvusVectorRecord, ...],
    ) -> None:
        self.collections[collection_name] = records


async def make_publisher(
    *,
    dimension: int = 32,
) -> tuple[MilvusIndexPublisher, FakeMilvusClient]:
    client = FakeMilvusClient()
    await client.create_collection(
        ACTIVE_COLLECTION,
        dimension=dimension,
    )
    await client.switch_alias(ALIAS, ACTIVE_COLLECTION)
    return (
        MilvusIndexPublisher(
            client=client,
            embedding_gateway=FakeEmbeddingGateway(
                dimension=dimension
            ),
        ),
        client,
    )


def test_staging_writes_vectors_without_switching_alias() -> None:
    async def scenario():
        publisher, client = await make_publisher()
        staged = await publisher.stage(
            make_snapshot(),
            alias=ALIAS,
            collection_name=STAGING_COLLECTION,
        )
        return (
            staged,
            await client.resolve_alias(ALIAS),
            await client.fetch_records(STAGING_COLLECTION),
        )

    staged, alias_target, records = asyncio.run(scenario())

    assert alias_target == ACTIVE_COLLECTION
    assert staged.collection_name == STAGING_COLLECTION
    assert staged.previous_collection == ACTIVE_COLLECTION
    assert staged.dimension == 32
    assert len(records) == 2
    assert [record.chunk_id for record in records] == [
        "chunk-0",
        "chunk-1",
    ]


def test_promotion_switches_alias_and_rollback_restores_previous() -> None:
    async def scenario():
        publisher, client = await make_publisher()
        staged = await publisher.stage(
            make_snapshot(),
            alias=ALIAS,
            collection_name=STAGING_COLLECTION,
        )
        previous = await publisher.promote(staged)
        after_promote = await client.resolve_alias(ALIAS)
        await publisher.rollback(
            alias=ALIAS,
            previous_collection=previous,
        )
        after_rollback = await client.resolve_alias(ALIAS)
        return previous, after_promote, after_rollback

    previous, after_promote, after_rollback = asyncio.run(scenario())

    assert previous == ACTIVE_COLLECTION
    assert after_promote == STAGING_COLLECTION
    assert after_rollback == ACTIVE_COLLECTION


def test_validation_failure_keeps_current_alias_unchanged() -> None:
    async def scenario():
        publisher, client = await make_publisher()
        staged = await publisher.stage(
            make_snapshot(),
            alias=ALIAS,
            collection_name=STAGING_COLLECTION,
        )
        records = await client.fetch_records(STAGING_COLLECTION)
        client.replace_records(
            STAGING_COLLECTION,
            (
                replace(records[0], vector=(1.0, 0.0)),
                records[1],
            ),
        )
        with pytest.raises(
            ConflictError,
            match="dimension",
        ):
            await publisher.promote(staged)
        return await client.resolve_alias(ALIAS)

    assert asyncio.run(scenario()) == ACTIVE_COLLECTION


def test_alias_change_after_staging_prevents_promotion() -> None:
    async def scenario():
        publisher, client = await make_publisher()
        staged = await publisher.stage(
            make_snapshot(),
            alias=ALIAS,
            collection_name=STAGING_COLLECTION,
        )
        other = "set-v1-other"
        await client.create_collection(other, dimension=32)
        await client.switch_alias(ALIAS, other)
        with pytest.raises(
            ConflictError,
            match="alias changed",
        ):
            await publisher.promote(staged)
        return await client.resolve_alias(ALIAS)

    assert asyncio.run(scenario()) == "set-v1-other"


def test_delete_rejects_active_collection_and_removes_staging() -> None:
    async def scenario():
        publisher, client = await make_publisher()
        await publisher.stage(
            make_snapshot(),
            alias=ALIAS,
            collection_name=STAGING_COLLECTION,
        )
        with pytest.raises(
            ConflictError,
            match="active collection",
        ):
            await publisher.delete(
                ACTIVE_COLLECTION,
                alias=ALIAS,
            )
        await publisher.delete(
            STAGING_COLLECTION,
            alias=ALIAS,
        )
        return (
            await client.fetch_records(ACTIVE_COLLECTION),
            await client.fetch_records(STAGING_COLLECTION),
        )

    active, staging = asyncio.run(scenario())
    assert active == ()
    assert staging == ()
