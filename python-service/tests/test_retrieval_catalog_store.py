"""Tests for metadata-only course index catalog persistence and recovery."""

import asyncio
import json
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
from app.modules.knowledge_engine.retrieval.catalog_store import (
    InMemoryIndexCatalogStore,
    IndexCatalogRecord,
)
from app.core.exceptions import ResourceNotFoundError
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


CREATED_AT = datetime(2026, 12, 11, 10, 0, tzinfo=UTC)


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="teacher-1",
        roles=("teacher",),
        permissions=("resource:read",),
        tenant_id="tenant-a",
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT.replace(year=2027),
        request_id="request-catalog-store",
        session_id=None,
    )


def make_snapshot() -> ChunkSetSnapshot:
    document = ParsedDocument(
        document_id="doc-trees",
        resource_id="resource-trees",
        resource_version="03",
        course_id="course-2026",
        parser_name="text",
        parser_version="1.0.0",
        status="SUCCEEDED",
        title="数据结构",
        sections=[],
        page_count=1,
        slide_count=None,
        transcript_ref=None,
        created_at=CREATED_AT,
    )
    chunk_set = DocumentChunkSet(
        chunk_set_id="set-trees",
        document_id=document.document_id,
        resource_id=document.resource_id,
        resource_version=document.resource_version,
        course_id=document.course_id,
        chunker_name="text-window",
        chunker_version="1.0.0",
        chunk_config_hash="config-trees",
        status="ACTIVE",
        created_at=CREATED_AT,
        activated_at=CREATED_AT,
    )
    chunk = DocumentChunk(
        chunk_id="chunk-trees",
        chunk_set_id=chunk_set.chunk_set_id,
        chunk_config_hash=chunk_set.chunk_config_hash,
        document_id=document.document_id,
        resource_id=document.resource_id,
        resource_version=document.resource_version,
        course_id=document.course_id,
        chapter_id="chapter-trees",
        parent_chunk_id=None,
        chunk_index=0,
        content="二叉树包含子节点",
        content_hash="sha256:chunk-trees",
        section_path=["数据结构", "树"],
        source_locator=SourceLocator(
            page_start=1,
            page_end=1,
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


class SnapshotLoader:
    def __init__(self, snapshot: ChunkSetSnapshot) -> None:
        self.snapshot = snapshot
        self.calls: list[tuple[str, str]] = []

    async def load_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> ChunkSetSnapshot:
        self.calls.append((document_id, chunk_set_id))
        return self.snapshot


class MappingSnapshotLoader:
    def __init__(
        self,
        snapshots: tuple[ChunkSetSnapshot, ...],
    ) -> None:
        self.snapshots = {
            (snapshot.document.document_id, snapshot.chunk_set.chunk_set_id):
            snapshot
            for snapshot in snapshots
        }

    async def load_chunk_set(
        self,
        document_id: str,
        chunk_set_id: str,
        *,
        principal: VerifiedUserContext,
    ) -> ChunkSetSnapshot:
        snapshot = self.snapshots.get((document_id, chunk_set_id))
        if snapshot is None:
            raise ResourceNotFoundError("chunk set not found")
        return snapshot


class AllowAllPolicy:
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
        return chunks


def make_catalog() -> CourseIndexCatalog:
    return CourseIndexCatalog(
        lexical_index_factory=InMemoryBM25Index,
        dense_index_factory=lambda: InMemoryVectorIndex(
            FakeEmbeddingGateway(dimension=32)
        ),
    )


def test_catalog_store_round_trip_contains_metadata_but_not_chunk_text() -> None:
    async def scenario():
        catalog = make_catalog()
        snapshot = make_snapshot()
        await catalog.upsert(snapshot)
        store = InMemoryIndexCatalogStore()
        records = await catalog.persist(store)
        loaded = await store.load()
        encoded = json.dumps(
            [record.to_dict() for record in loaded],
            sort_keys=True,
        )
        return records, loaded, encoded

    records, loaded, encoded = asyncio.run(scenario())

    assert len(records) == 1
    assert loaded == records
    assert records[0].document_id == "doc-trees"
    assert records[0].chunk_set_id == "set-trees"
    assert records[0].resource_version == "03"
    assert records[0].embedding_dimension == 32
    assert records[0].embedded_chunk_count == 1
    assert "二叉树包含子节点" not in encoded
    assert "content" not in encoded


def test_index_catalog_restores_indexes_from_metadata_and_public_loader() -> None:
    snapshot = make_snapshot()
    loader = SnapshotLoader(snapshot)
    store = InMemoryIndexCatalogStore()

    async def scenario():
        original = make_catalog()
        await original.upsert(snapshot)
        await original.persist(store)

        restored = make_catalog()
        descriptors = await restored.restore(
            store,
            snapshot_loader=loader,
            principal=make_principal(),
        )
        service = RetrievalApplicationService(
            course_index=restored,
            access_policy=AllowAllPolicy(),
        )
        result = await service.search(
            "二叉树",
            course_id="course-2026",
            principal=make_principal(),
        )
        return descriptors, result

    descriptors, result = asyncio.run(scenario())

    assert loader.calls == [("doc-trees", "set-trees")]
    assert descriptors[0].chunk_set_ids == ("set-trees",)
    assert [evidence.chunk_id for evidence in result.evidences] == [
        "chunk-trees"
    ]


def test_catalog_record_dict_round_trip_preserves_version_type() -> None:
    record = IndexCatalogRecord(
        document_id="doc",
        chunk_set_id="set",
        course_id="course",
        resource_id="resource",
        resource_version="03",
        chunk_config_hash="config",
        lexical_index_version="bm25-1",
        dense_index_version="dense-1",
        embedding_model_version="fake-embedding-v1",
        embedding_dimension=32,
        embedded_chunk_count=2,
    )

    restored = IndexCatalogRecord.from_dict(record.to_dict())

    assert restored == record
    assert restored.resource_version == "03"


def test_restore_is_atomic_when_one_snapshot_is_missing() -> None:
    first = make_snapshot()
    second = make_snapshot()
    second = ChunkSetSnapshot(
        document=second.document.model_copy(
            update={
                "document_id": "doc-other",
                "resource_id": "resource-other",
            }
        ),
        chunk_set=second.chunk_set.model_copy(
            update={
                "document_id": "doc-other",
                "resource_id": "resource-other",
                "chunk_set_id": "set-other",
                "chunk_config_hash": "config-other",
            }
        ),
        chunks=(
            second.chunks[0].model_copy(
                update={
                    "document_id": "doc-other",
                    "resource_id": "resource-other",
                    "chunk_set_id": "set-other",
                    "chunk_config_hash": "config-other",
                    "chunk_id": "chunk-other",
                }
            ),
        ),
    )

    async def scenario():
        records = []
        for snapshot in (first, second):
            source_catalog = make_catalog()
            await source_catalog.upsert(snapshot)
            records.extend(await source_catalog.records())
        store = InMemoryIndexCatalogStore()
        await store.save(tuple(records))
        restored = make_catalog()
        loader = MappingSnapshotLoader((first,))
        with pytest.raises(ResourceNotFoundError):
            await restored.restore(
                store,
                snapshot_loader=loader,
                principal=make_principal(),
            )
        return await restored.descriptor("course-2026")

    assert asyncio.run(scenario()) is None


def test_restore_applies_new_resource_version_replacement_rules() -> None:
    first = make_snapshot()
    second = make_snapshot()
    second = ChunkSetSnapshot(
        document=second.document.model_copy(
            update={
                "document_id": "doc-trees-v2",
                "resource_version": "04",
            }
        ),
        chunk_set=second.chunk_set.model_copy(
            update={
                "document_id": "doc-trees-v2",
                "resource_version": "04",
                "chunk_set_id": "set-trees-v2",
                "chunk_config_hash": "config-trees-v2",
            }
        ),
        chunks=(
            second.chunks[0].model_copy(
                update={
                    "document_id": "doc-trees-v2",
                    "resource_version": "04",
                    "chunk_set_id": "set-trees-v2",
                    "chunk_config_hash": "config-trees-v2",
                    "chunk_id": "chunk-trees-v2",
                }
            ),
        ),
    )

    async def scenario():
        records = []
        for snapshot in (first, second):
            source_catalog = make_catalog()
            await source_catalog.upsert(snapshot)
            records.extend(await source_catalog.records())
        store = InMemoryIndexCatalogStore()
        await store.save(tuple(records))
        restored = make_catalog()
        descriptors = await restored.restore(
            store,
            snapshot_loader=MappingSnapshotLoader((first, second)),
            principal=make_principal(),
        )
        return descriptors

    descriptors = asyncio.run(scenario())

    assert len(descriptors) == 1
    assert descriptors[0].chunk_set_ids == ("set-trees-v2",)
