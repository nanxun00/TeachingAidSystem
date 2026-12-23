"""Real Milvus client adapter backed by the official pymilvus SDK."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import importlib
import sys
import threading
from typing import Any, Protocol

from app.core.exceptions import ConflictError, DependencyUnavailableError
from app.modules.knowledge_engine.schemas import DocumentChunk
from app.modules.knowledge_engine.retrieval.milvus import MilvusVectorRecord


CHUNK_ID_FIELD = "chunk_id"
VECTOR_FIELD = "vector"
COURSE_ID_FIELD = "course_id"
RESOURCE_ID_FIELD = "resource_id"
RESOURCE_VERSION_FIELD = "resource_version"
RESOURCE_VERSION_TYPE_FIELD = "resource_version_type"
CHUNK_SET_ID_FIELD = "chunk_set_id"
CHUNK_CONFIG_HASH_FIELD = "chunk_config_hash"
EMBEDDING_MODEL_VERSION_FIELD = "embedding_model_version"
CHUNK_JSON_FIELD = "chunk_json"

_RECORD_FIELDS = (
    CHUNK_ID_FIELD,
    COURSE_ID_FIELD,
    RESOURCE_ID_FIELD,
    RESOURCE_VERSION_FIELD,
    RESOURCE_VERSION_TYPE_FIELD,
    CHUNK_SET_ID_FIELD,
    CHUNK_CONFIG_HASH_FIELD,
    EMBEDDING_MODEL_VERSION_FIELD,
    CHUNK_JSON_FIELD,
)
_FETCH_FIELDS = (*_RECORD_FIELDS, VECTOR_FIELD)
_PYMILVUS_IMPORT_LOCK = threading.Lock()


def _import_pymilvus() -> Any:
    """Import pymilvus without letting it load the project's .env file.

    pymilvus 2.4 calls dotenv.load_dotenv() while importing its settings
    module. The application owns environment loading, so importing an SDK
    must not mutate process environment variables as a side effect.
    """

    with _PYMILVUS_IMPORT_LOCK:
        existing = sys.modules.get("pymilvus")
        if existing is not None:
            return existing
        import dotenv

        original = dotenv.load_dotenv
        dotenv.load_dotenv = lambda *args, **kwargs: False
        try:
            return importlib.import_module("pymilvus")
        finally:
            dotenv.load_dotenv = original


class _QueryIterator(Protocol):
    def next(self) -> list[dict[str, Any]]: ...

    def close(self) -> None: ...


class PyMilvusSdk(Protocol):
    def has_collection(
        self,
        collection_name: str,
        timeout: float | None = None,
    ) -> bool: ...

    def create_schema(self, **kwargs: object) -> Any: ...

    def prepare_index_params(self) -> Any: ...

    def create_collection(self, collection_name: str, **kwargs: object) -> Any: ...

    def drop_collection(
        self,
        collection_name: str,
        timeout: float | None = None,
    ) -> Any: ...

    def upsert(
        self,
        collection_name: str,
        data: list[dict[str, Any]],
        timeout: float | None = None,
    ) -> Any: ...

    def flush(
        self,
        collection_name: str,
        timeout: float | None = None,
    ) -> Any: ...

    def query_iterator(
        self,
        collection_name: str,
        *,
        batch_size: int,
        limit: int,
        filter: str,
        output_fields: list[str],
        timeout: float | None = None,
    ) -> _QueryIterator: ...

    def describe_alias(
        self,
        alias: str,
        timeout: float | None = None,
    ) -> dict[str, Any]: ...

    def create_alias(
        self,
        collection_name: str,
        alias: str,
        timeout: float | None = None,
    ) -> Any: ...

    def alter_alias(
        self,
        collection_name: str,
        alias: str,
        timeout: float | None = None,
    ) -> Any: ...

    def drop_alias(
        self,
        alias: str,
        timeout: float | None = None,
    ) -> Any: ...

    def get_collection_stats(
        self,
        collection_name: str,
        timeout: float | None = None,
    ) -> dict[str, Any]: ...

    def search(
        self,
        collection_name: str,
        data: list[list[float]],
        **kwargs: object,
    ) -> list[list[dict[str, Any]]]: ...

    def close(self) -> None: ...


class PyMilvusClient:
    """Implements Milvus lifecycle and search boundaries with pymilvus."""

    def __init__(
        self,
        sdk_client: PyMilvusSdk,
        *,
        metric_type: str = "COSINE",
        index_type: str = "HNSW",
        index_params: Mapping[str, object] | None = None,
        search_params: Mapping[str, object] | None = None,
        timeout: float | None = 10.0,
        query_page_size: int = 1000,
    ) -> None:
        if not metric_type.strip():
            raise ValueError("metric_type must be non-empty")
        if not index_type.strip():
            raise ValueError("index_type must be non-empty")
        if timeout is not None and timeout <= 0:
            raise ValueError("timeout must be positive")
        if query_page_size < 1:
            raise ValueError("query_page_size must be positive")
        self._sdk = sdk_client
        self._metric_type = metric_type
        self._index_type = index_type
        self._index_params = dict(
            index_params or {"M": 16, "efConstruction": 200}
        )
        self._search_params = dict(search_params or {"ef": 64})
        self._timeout = timeout
        self._query_page_size = query_page_size

    @classmethod
    def connect(
        cls,
        *,
        uri: str,
        user: str = "",
        password: str = "",
        token: str = "",
        db_name: str = "",
        timeout: float = 10.0,
        metric_type: str = "COSINE",
        index_type: str = "HNSW",
        index_params: Mapping[str, object] | None = None,
        search_params: Mapping[str, object] | None = None,
        query_page_size: int = 1000,
    ) -> PyMilvusClient:
        SdkMilvusClient = _import_pymilvus().MilvusClient

        if not uri.strip():
            raise ValueError("Milvus uri must be non-empty")
        try:
            sdk_client = SdkMilvusClient(
                uri=uri,
                user=user,
                password=password,
                token=token,
                db_name=db_name,
                timeout=timeout,
            )
        except Exception as exc:
            raise DependencyUnavailableError("Milvus client is unavailable") from exc
        return cls(
            sdk_client,
            metric_type=metric_type,
            index_type=index_type,
            index_params=index_params,
            search_params=search_params,
            timeout=timeout,
            query_page_size=query_page_size,
        )

    async def create_collection(
        self,
        collection_name: str,
        *,
        dimension: int,
    ) -> None:
        if dimension < 1:
            raise ValueError("dimension must be positive")
        if await self.has_collection(collection_name):
            raise ConflictError("Milvus collection already exists")
        schema = _create_schema(self._sdk, dimension=dimension)
        index_params = _create_index_params(
            self._sdk,
            index_type=self._index_type,
            metric_type=self._metric_type,
            params=self._index_params,
        )
        await self._call(
            self._sdk.create_collection,
            collection_name,
            schema=schema,
            index_params=index_params,
        )

    async def upsert_records(
        self,
        collection_name: str,
        records: tuple[MilvusVectorRecord, ...],
    ) -> None:
        rows = [_record_to_row(record) for record in records]
        await self._call(self._sdk.upsert, collection_name, data=rows)
        await self._call(self._sdk.flush, collection_name)

    async def fetch_records(
        self,
        collection_name: str,
    ) -> tuple[MilvusVectorRecord, ...]:
        def fetch() -> list[dict[str, Any]]:
            iterator = self._sdk.query_iterator(
                collection_name,
                batch_size=self._query_page_size,
                limit=-1,
                filter="",
                output_fields=list(_FETCH_FIELDS),
                timeout=self._timeout,
            )
            rows: list[dict[str, Any]] = []
            try:
                while True:
                    batch = iterator.next()
                    if not batch:
                        return rows
                    rows.extend(batch)
            finally:
                iterator.close()

        rows = await self._call(fetch, pass_timeout=False)
        return tuple(_record_from_row(row) for row in rows)

    async def resolve_alias(self, alias: str) -> str | None:
        try:
            result = await asyncio.to_thread(
                self._sdk.describe_alias,
                alias,
                timeout=self._timeout,
            )
        except Exception as exc:
            if _alias_not_found(exc):
                return None
            raise DependencyUnavailableError("Milvus request failed") from exc
        collection_name = result.get("collection_name")
        return str(collection_name) if collection_name else None

    async def switch_alias(
        self,
        alias: str,
        collection_name: str | None,
    ) -> None:
        current = await self.resolve_alias(alias)
        if collection_name is None:
            if current is not None:
                await self._call(self._sdk.drop_alias, alias)
            return
        if current == collection_name:
            return
        if current is None:
            await self._call(
                self._sdk.create_alias,
                collection_name,
                alias,
            )
        else:
            await self._call(
                self._sdk.alter_alias,
                collection_name,
                alias,
            )

    async def drop_collection(self, collection_name: str) -> None:
        if not await self.has_collection(collection_name):
            return
        await self._call(self._sdk.drop_collection, collection_name)

    async def has_collection(self, collection_name: str) -> bool:
        return bool(
            await self._call(
                self._sdk.has_collection,
                collection_name,
            )
        )

    async def count_records(self, collection_name: str) -> int:
        stats = await self._call(
            self._sdk.get_collection_stats,
            collection_name,
        )
        raw = stats.get("row_count", stats.get("rowCount", 0))
        try:
            return int(raw)
        except (TypeError, ValueError) as exc:
            raise DependencyUnavailableError(
                "Milvus returned an invalid row count"
            ) from exc

    async def search_records(
        self,
        collection_name: str,
        *,
        query_vector: tuple[float, ...],
        course_id: str,
        limit: int,
    ) -> tuple[tuple[MilvusVectorRecord, float], ...]:
        if limit < 1:
            return ()
        filter_expression = (
            f'{COURSE_ID_FIELD} == "{_escape_filter_value(course_id)}"'
        )
        results = await self._call(
            self._sdk.search,
            collection_name,
            data=[list(query_vector)],
            anns_field=VECTOR_FIELD,
            filter=filter_expression,
            limit=limit,
            output_fields=list(_RECORD_FIELDS),
            search_params={
                "metric_type": self._metric_type,
                "params": self._search_params,
            },
        )
        if not results:
            return ()
        records: list[tuple[MilvusVectorRecord, float]] = []
        for hit in results[0]:
            entity = hit.get("entity")
            merged = dict(hit)
            if isinstance(entity, dict):
                merged.update(entity)
            score = float(hit.get("distance", 0.0))
            records.append((_record_from_row(merged), score))
        return tuple(records)

    async def close(self) -> None:
        close = getattr(self._sdk, "close", None)
        if close is not None:
            await self._call(close, pass_timeout=False)

    async def _call(
        self,
        function: Any,
        *args: Any,
        pass_timeout: bool = True,
        **kwargs: Any,
    ) -> Any:
        try:
            if pass_timeout:
                kwargs.setdefault("timeout", self._timeout)
            return await asyncio.to_thread(
                function,
                *args,
                **kwargs,
            )
        except ConflictError:
            raise
        except Exception as exc:
            raise DependencyUnavailableError("Milvus request failed") from exc


def _record_to_row(record: MilvusVectorRecord) -> dict[str, Any]:
    version_type = "int" if isinstance(record.resource_version, int) else "str"
    chunk_json = (
        record.chunk.model_dump(mode="json", by_alias=True)
        if record.chunk is not None
        else {}
    )
    return {
        CHUNK_ID_FIELD: record.chunk_id,
        VECTOR_FIELD: list(record.vector),
        COURSE_ID_FIELD: record.course_id,
        RESOURCE_ID_FIELD: record.resource_id,
        RESOURCE_VERSION_FIELD: str(record.resource_version),
        RESOURCE_VERSION_TYPE_FIELD: version_type,
        CHUNK_SET_ID_FIELD: record.chunk_set_id,
        CHUNK_CONFIG_HASH_FIELD: record.chunk_config_hash,
        EMBEDDING_MODEL_VERSION_FIELD: record.embedding_model_version,
        CHUNK_JSON_FIELD: chunk_json,
    }


def _record_from_row(row: dict[str, Any]) -> MilvusVectorRecord:
    raw_version = row.get(RESOURCE_VERSION_FIELD, "")
    version: str | int = str(raw_version)
    if row.get(RESOURCE_VERSION_TYPE_FIELD) == "int":
        try:
            version = int(version)
        except ValueError:
            version = str(raw_version)
    chunk: DocumentChunk | None = None
    raw_chunk = row.get(CHUNK_JSON_FIELD)
    if isinstance(raw_chunk, dict) and raw_chunk:
        chunk = DocumentChunk.model_validate(raw_chunk)
    elif isinstance(raw_chunk, str) and raw_chunk:
        chunk = DocumentChunk.model_validate_json(raw_chunk)
    raw_vector = row.get(VECTOR_FIELD, ())
    return MilvusVectorRecord(
        chunk_id=str(row.get(CHUNK_ID_FIELD, "")),
        course_id=str(row.get(COURSE_ID_FIELD, "")),
        resource_id=str(row.get(RESOURCE_ID_FIELD, "")),
        resource_version=version,
        chunk_set_id=str(row.get(CHUNK_SET_ID_FIELD, "")),
        chunk_config_hash=str(row.get(CHUNK_CONFIG_HASH_FIELD, "")),
        embedding_model_version=str(
            row.get(EMBEDDING_MODEL_VERSION_FIELD, "")
        ),
        vector=tuple(float(value) for value in raw_vector),
        chunk=chunk,
    )


def _alias_not_found(error: Exception) -> bool:
    message = str(error).casefold()
    return "alias" in message and (
        "not found" in message
        or "not exist" in message
        or "doesn't exist" in message
        or "cannot find" in message
        or "no alias" in message
    )


def _escape_filter_value(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _create_schema(sdk: PyMilvusSdk, *, dimension: int) -> Any:
    # pymilvus loads dotenv files during import; keep it lazy so importing
    # the Retrieval module cannot mutate the application environment.
    DataType = _import_pymilvus().DataType

    schema = sdk.create_schema(
        auto_id=False,
        enable_dynamic_field=False,
    )
    schema.add_field(
        field_name=CHUNK_ID_FIELD,
        datatype=DataType.VARCHAR,
        is_primary=True,
        max_length=512,
    )
    schema.add_field(
        field_name=VECTOR_FIELD,
        datatype=DataType.FLOAT_VECTOR,
        dim=dimension,
    )
    for field_name, max_length in (
        (COURSE_ID_FIELD, 512),
        (RESOURCE_ID_FIELD, 512),
        (RESOURCE_VERSION_FIELD, 512),
        (RESOURCE_VERSION_TYPE_FIELD, 16),
        (CHUNK_SET_ID_FIELD, 512),
        (CHUNK_CONFIG_HASH_FIELD, 512),
        (EMBEDDING_MODEL_VERSION_FIELD, 512),
    ):
        schema.add_field(
            field_name=field_name,
            datatype=DataType.VARCHAR,
            max_length=max_length,
        )
    schema.add_field(
        field_name=CHUNK_JSON_FIELD,
        datatype=DataType.JSON,
    )
    return schema


def _create_index_params(
    sdk: PyMilvusSdk,
    *,
    index_type: str,
    metric_type: str,
    params: Mapping[str, object],
) -> Any:
    index_params = sdk.prepare_index_params()
    index_params.add_index(
        field_name=VECTOR_FIELD,
        index_type=index_type,
        metric_type=metric_type,
        params=dict(params),
    )
    return index_params
