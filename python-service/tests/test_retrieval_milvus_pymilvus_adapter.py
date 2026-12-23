"""Unit tests for the pymilvus-backed Milvus client and dense index."""

import asyncio
from datetime import UTC, datetime
from math import sqrt
import os
from pathlib import Path
import subprocess
import sys

import pytest

from app.contracts.resources import ParsedDocument, SourceLocator
from app.core.exceptions import ConflictError
from app.modules.knowledge_engine.retrieval.embeddings import (
    FakeEmbeddingGateway,
)
from app.modules.knowledge_engine.retrieval.milvus import (
    MilvusIndexPublisher,
)
from app.modules.knowledge_engine.retrieval.milvus_pymilvus import (
    CHUNK_ID_FIELD,
    CHUNK_JSON_FIELD,
    VECTOR_FIELD,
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


CREATED_AT = datetime(2026, 12, 19, 10, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def restore_settings_environment():
    from app.core.config import Settings

    names = {name.upper() for name in Settings.model_fields}
    before = {name: os.environ.get(name) for name in names}
    yield
    for name, value in before.items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value


def make_snapshot(
    *,
    chunk_set_id: str = "set-milvus-v1",
    config_hash: str = "config-v1",
    chunk_id_prefix: str = "chunk",
) -> ChunkSetSnapshot:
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
        chunk_set_id=chunk_set_id,
        chunker_name="text-window",
        chunker_version="1.0.0",
        chunk_config_hash=config_hash,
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
            chunk_id=f"{chunk_id_prefix}-{index}",
            parent_chunk_id=None,
            chunk_index=index,
            content=content,
            content_hash=f"sha256:{chunk_id_prefix}-{index}",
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


class _Schema:
    def __init__(self, **kwargs: object) -> None:
        self.options = kwargs
        self.fields: dict[str, dict[str, object]] = {}

    def add_field(self, field_name: str, datatype: object, **kwargs: object) -> None:
        self.fields[field_name] = {"datatype": datatype, **kwargs}


class _IndexParams:
    def __init__(self) -> None:
        self.items: list[dict[str, object]] = []

    def add_index(self, field_name: str, index_type: str, **kwargs: object) -> None:
        self.items.append(
            {
                "field_name": field_name,
                "index_type": index_type,
                **kwargs,
            }
        )


class _Iterator:
    def __init__(self, rows: list[dict[str, object]]) -> None:
        self._rows = rows
        self._read = False

    def next(self) -> list[dict[str, object]]:
        if self._read:
            return []
        self._read = True
        return list(self._rows)

    def close(self) -> None:
        return None


class FakePyMilvusSdk:
    def __init__(self) -> None:
        self.collections: dict[str, list[dict[str, object]]] = {}
        self.schemas: dict[str, _Schema] = {}
        self.index_params: dict[str, _IndexParams] = {}
        self.aliases: dict[str, str] = {}
        self.closed = False

    def has_collection(
        self,
        collection_name: str,
        timeout: float | None = None,
    ) -> bool:
        return collection_name in self.collections

    def create_schema(self, **kwargs: object) -> _Schema:
        return _Schema(**kwargs)

    def prepare_index_params(self) -> _IndexParams:
        return _IndexParams()

    def create_collection(
        self,
        collection_name: str,
        *,
        schema: _Schema,
        index_params: _IndexParams,
        timeout: float | None = None,
    ) -> None:
        if collection_name in self.collections:
            raise RuntimeError("collection already exists")
        self.collections[collection_name] = []
        self.schemas[collection_name] = schema
        self.index_params[collection_name] = index_params

    def drop_collection(
        self,
        collection_name: str,
        timeout: float | None = None,
    ) -> None:
        self.collections.pop(collection_name, None)
        self.schemas.pop(collection_name, None)
        self.index_params.pop(collection_name, None)
        for alias, target in tuple(self.aliases.items()):
            if target == collection_name:
                self.aliases.pop(alias, None)

    def upsert(
        self,
        collection_name: str,
        data: list[dict[str, object]],
        timeout: float | None = None,
    ) -> None:
        existing = {
            str(row[CHUNK_ID_FIELD]): row
            for row in self.collections[collection_name]
        }
        for row in data:
            existing[str(row[CHUNK_ID_FIELD])] = dict(row)
        self.collections[collection_name] = list(existing.values())

    def flush(
        self,
        collection_name: str,
        timeout: float | None = None,
    ) -> None:
        return None

    def query_iterator(
        self,
        collection_name: str,
        *,
        batch_size: int,
        limit: int,
        filter: str,
        output_fields: list[str],
        timeout: float | None = None,
    ) -> _Iterator:
        return _Iterator(self.collections.get(collection_name, []))

    def describe_alias(
        self,
        alias: str,
        timeout: float | None = None,
    ) -> dict[str, object]:
        target = self.aliases.get(alias)
        if target is None:
            raise RuntimeError("alias not found")
        return {"alias": alias, "collection_name": target}

    def create_alias(
        self,
        collection_name: str,
        alias: str,
        timeout: float | None = None,
    ) -> None:
        self.aliases[alias] = collection_name

    def alter_alias(
        self,
        collection_name: str,
        alias: str,
        timeout: float | None = None,
    ) -> None:
        self.aliases[alias] = collection_name

    def drop_alias(
        self,
        alias: str,
        timeout: float | None = None,
    ) -> None:
        self.aliases.pop(alias, None)

    def get_collection_stats(
        self,
        collection_name: str,
        timeout: float | None = None,
    ) -> dict[str, object]:
        return {"row_count": len(self.collections[collection_name])}

    def search(
        self,
        collection_name: str,
        data: list[list[float]],
        *,
        anns_field: str,
        filter: str,
        limit: int,
        output_fields: list[str],
        search_params: dict[str, object],
        timeout: float | None = None,
    ) -> list[list[dict[str, object]]]:
        course_id = filter.split('"', 2)[1]
        query = tuple(data[0])
        scored: list[tuple[float, dict[str, object]]] = []
        for row in self.collections[collection_name]:
            if row.get("course_id") != course_id:
                continue
            entity = {
                field: row[field]
                for field in output_fields
                if field in row
            }
            scored.append((_cosine(query, tuple(row[VECTOR_FIELD])), entity))
        scored.sort(key=lambda item: -item[0])
        return [[
            {"distance": score, "entity": entity}
            for score, entity in scored[:limit]
        ]]

    def close(self) -> None:
        self.closed = True


def _cosine(left: tuple[float, ...], right: tuple[float, ...]) -> float:
    numerator = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = sqrt(sum(value * value for value in left))
    right_norm = sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return numerator / (left_norm * right_norm)


def test_pymilvus_client_creates_schema_and_runs_alias_lifecycle() -> None:
    sdk = FakePyMilvusSdk()
    client = PyMilvusClient(sdk)
    snapshot = make_snapshot()
    publisher = MilvusIndexPublisher(
        client=client,
        embedding_gateway=FakeEmbeddingGateway(dimension=32),
    )

    async def scenario():
        await client.create_collection("set-v1-active", dimension=32)
        await client.switch_alias("course-active", "set-v1-active")
        staged = await publisher.stage(
            snapshot,
            alias="course-active",
            collection_name="set-v2-staging",
        )
        before = await client.resolve_alias("course-active")
        previous = await publisher.promote(staged)
        after = await client.resolve_alias("course-active")
        await publisher.rollback(
            alias="course-active",
            previous_collection=previous,
        )
        rolled_back = await client.resolve_alias("course-active")
        records = await client.fetch_records("set-v2-staging")
        return staged, before, after, rolled_back, records

    staged, before, after, rolled_back, records = asyncio.run(scenario())
    schema = sdk.schemas["set-v2-staging"]

    assert schema.fields[CHUNK_ID_FIELD]["is_primary"] is True
    assert schema.fields[VECTOR_FIELD]["dim"] == 32
    assert CHUNK_JSON_FIELD in schema.fields
    assert sdk.index_params["set-v2-staging"].items[0]["index_type"] == "HNSW"
    assert before == "set-v1-active"
    assert after == "set-v2-staging"
    assert rolled_back == "set-v1-active"
    assert staged.previous_collection == "set-v1-active"
    assert len(records) == 2
    assert records[0].chunk is not None
    assert records[0].chunk.chunk_id == "chunk-0"
    assert len(records[0].vector) == 32


def test_milvus_vector_index_builds_searches_and_deletes() -> None:
    sdk = FakePyMilvusSdk()
    client = PyMilvusClient(sdk)
    index = MilvusVectorIndex(
        client=client,
        embedding_gateway=FakeEmbeddingGateway(dimension=32),
        collection_prefix="teaching-aid-test",
    )
    snapshot = make_snapshot()

    async def scenario():
        descriptor = await index.build(snapshot.chunks)
        valid = await index.validate()
        hits = await index.search(
            "二叉树子节点",
            course_id="course-milvus",
            limit=2,
        )
        await index.delete()
        valid_after_delete = await index.validate()
        with pytest.raises(ConflictError):
            await index.search(
                "二叉树",
                course_id="course-milvus",
                limit=2,
            )
        return descriptor, valid, hits, valid_after_delete

    descriptor, valid, hits, valid_after_delete = asyncio.run(scenario())

    assert descriptor.chunk_count == 2
    assert valid is True
    assert valid_after_delete is False
    assert hits
    assert hits[0].chunk.chunk_id == "chunk-0"
    assert hits[0].score > 0


def test_real_pymilvus_sdk_accepts_schema_and_hnsw_index_params() -> None:
    # Run in a child process because importing pymilvus loads dotenv files
    # into the current process environment.
    service_root = Path(__file__).parents[1]
    script = """
from pymilvus import MilvusClient
from app.modules.knowledge_engine.retrieval.milvus_pymilvus import (
    _create_index_params,
    _create_schema,
)

sdk = object.__new__(MilvusClient)
schema = _create_schema(sdk, dimension=1024)
index_params = _create_index_params(
    sdk,
    index_type="HNSW",
    metric_type="COSINE",
    params={"M": 16, "efConstruction": 200},
)
fields = {field.name: field for field in schema.fields}
assert fields["chunk_id"].is_primary is True
assert fields["vector"].params["dim"] == 1024
assert "chunk_json" in fields
item = list(index_params)[0]
index = item.to_dict() if hasattr(item, "to_dict") else item
assert index["field_name"] == "vector"
assert index["index_type"] == "HNSW"
assert index["metric_type"] == "COSINE"
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=service_root,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_importing_pymilvus_through_adapter_does_not_load_dotenv() -> None:
    service_root = Path(__file__).parents[1]
    script = """
import os
before = os.environ.get("JAVA_SERVICE_URL")
from app.modules.knowledge_engine.retrieval.milvus_pymilvus import (
    _import_pymilvus,
)
_import_pymilvus()
assert os.environ.get("JAVA_SERVICE_URL") == before
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=service_root,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr
