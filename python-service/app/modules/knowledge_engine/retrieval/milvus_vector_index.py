"""Milvus-backed dense RetrievalIndex with a caller-supplied collection prefix."""

from __future__ import annotations

import hashlib
from math import isfinite
import re
from typing import Protocol

from app.core.exceptions import ConflictError, ModelUnavailableError
from app.modules.knowledge_engine.schemas import DocumentChunk
from app.modules.knowledge_engine.retrieval.embeddings import EmbeddingGateway
from app.modules.knowledge_engine.retrieval.index import (
    RetrievalIndexDescriptor,
    ScoredChunk,
)
from app.modules.knowledge_engine.retrieval.milvus import MilvusVectorRecord


class MilvusVectorIndexClient(Protocol):
    async def has_collection(self, collection_name: str) -> bool: ...

    async def create_collection(
        self,
        collection_name: str,
        *,
        dimension: int,
    ) -> None: ...

    async def upsert_records(
        self,
        collection_name: str,
        records: tuple[MilvusVectorRecord, ...],
    ) -> None: ...

    async def drop_collection(self, collection_name: str) -> None: ...

    async def count_records(self, collection_name: str) -> int: ...

    async def search_records(
        self,
        collection_name: str,
        *,
        query_vector: tuple[float, ...],
        course_id: str,
        limit: int,
    ) -> tuple[tuple[MilvusVectorRecord, float], ...]: ...


class MilvusVectorIndex:
    """Dense index backed by one Milvus collection per Chunk Set."""

    def __init__(
        self,
        *,
        client: MilvusVectorIndexClient,
        embedding_gateway: EmbeddingGateway,
        collection_prefix: str,
    ) -> None:
        if not collection_prefix.strip():
            raise ValueError("collection_prefix must be non-empty")
        self._client = client
        self._embedding_gateway = embedding_gateway
        self._collection_prefix = collection_prefix
        self._collection_name: str | None = None
        self.descriptor: RetrievalIndexDescriptor | None = None

    async def build(
        self,
        chunks: tuple[DocumentChunk, ...],
        *,
        index_version: str | None = None,
        embedding_model_version: str | None = None,
    ) -> RetrievalIndexDescriptor:
        chunk_set_id, chunk_config_hash = _validate_chunk_set(chunks)
        collection_name = _collection_name(
            self._collection_prefix,
            chunk_set_id,
        )
        if await self._client.has_collection(collection_name):
            raise ConflictError("Milvus collection already exists")
        batch = await self._embedding_gateway.embed(
            tuple(_embedding_text(chunk) for chunk in chunks)
        )
        if (
            embedding_model_version is not None
            and embedding_model_version != batch.model_version
        ):
            raise ValueError("embedding model version does not match index")
        if len(batch.vectors) != len(chunks):
            raise ModelUnavailableError()

        records = tuple(
            MilvusVectorRecord(
                chunk_id=chunk.chunk_id,
                course_id=chunk.course_id,
                resource_id=chunk.resource_id,
                resource_version=chunk.resource_version,
                chunk_set_id=chunk.chunk_set_id,
                chunk_config_hash=chunk.chunk_config_hash,
                embedding_model_version=batch.model_version,
                vector=vector,
                chunk=chunk,
            )
            for chunk, vector in zip(
                chunks,
                batch.vectors,
                strict=True,
            )
        )
        created = False
        try:
            await self._client.create_collection(
                collection_name,
                dimension=batch.dimension,
            )
            created = True
            await self._client.upsert_records(collection_name, records)
        except Exception:
            if created:
                await self._client.drop_collection(collection_name)
            raise

        self._collection_name = collection_name
        self.descriptor = RetrievalIndexDescriptor(
            index_version=(
                index_version
                or (
                    f"dense-{batch.model_version}-"
                    f"{batch.dimension}:{chunk_set_id}"
                )
            ),
            strategy="dense",
            chunk_set_id=chunk_set_id,
            chunk_config_hash=chunk_config_hash,
            embedding_model_version=batch.model_version,
            embedding_dimension=batch.dimension,
            chunk_count=len(chunks),
        )
        return self.descriptor

    async def update(
        self,
        chunks: tuple[DocumentChunk, ...],
    ) -> RetrievalIndexDescriptor:
        if self.descriptor is None:
            raise ConflictError("retrieval index is not built")
        previous_index_version = self.descriptor.index_version
        previous_model_version = self.descriptor.embedding_model_version
        await self.delete()
        return await self.build(
            chunks,
            index_version=previous_index_version,
            embedding_model_version=previous_model_version,
        )

    async def rebuild(
        self,
        chunks: tuple[DocumentChunk, ...],
    ) -> RetrievalIndexDescriptor:
        await self.delete()
        return await self.build(chunks)

    async def delete(self) -> None:
        collection_name = self._collection_name
        self._collection_name = None
        self.descriptor = None
        if collection_name is not None:
            await self._client.drop_collection(collection_name)

    async def validate(self) -> bool:
        descriptor = self.descriptor
        collection_name = self._collection_name
        if descriptor is None or collection_name is None:
            return False
        if not await self._client.has_collection(collection_name):
            return False
        count = await self._client.count_records(collection_name)
        return count == descriptor.chunk_count

    async def search(
        self,
        query: str,
        *,
        course_id: str,
        limit: int,
    ) -> list[ScoredChunk]:
        descriptor = self.descriptor
        collection_name = self._collection_name
        if (
            descriptor is None
            or collection_name is None
            or not await self.validate()
        ):
            raise ConflictError("retrieval index is not built")
        if limit < 1:
            return []
        batch = await self._embedding_gateway.embed((query,))
        if (
            batch.model_version != descriptor.embedding_model_version
            or batch.dimension != descriptor.embedding_dimension
        ):
            raise ModelUnavailableError()
        results = await self._client.search_records(
            collection_name,
            query_vector=batch.vectors[0],
            course_id=course_id,
            limit=limit,
        )
        scored: list[ScoredChunk] = []
        for record, score in results:
            chunk = record.chunk
            if (
                chunk is None
                or chunk.course_id != course_id
                or chunk.chunk_set_id != descriptor.chunk_set_id
                or chunk.chunk_config_hash != descriptor.chunk_config_hash
                or record.embedding_model_version
                != descriptor.embedding_model_version
                or not isfinite(score)
            ):
                continue
            scored.append(ScoredChunk(chunk=chunk, score=score))
        return scored[:limit]


def _validate_chunk_set(
    chunks: tuple[DocumentChunk, ...],
) -> tuple[str, str]:
    if not chunks:
        raise ValueError("a dense index requires at least one chunk")
    chunk_set_ids = {chunk.chunk_set_id for chunk in chunks}
    config_hashes = {chunk.chunk_config_hash for chunk in chunks}
    if len(chunk_set_ids) > 1 or len(config_hashes) > 1:
        raise ValueError("one dense index must contain one Chunk Set")
    if len({chunk.chunk_id for chunk in chunks}) != len(chunks):
        raise ValueError("chunk ids must be unique")
    return next(iter(chunk_set_ids)), next(iter(config_hashes))


def _collection_name(prefix: str, chunk_set_id: str) -> str:
    safe_prefix = re.sub(r"[^A-Za-z0-9_]", "_", prefix).strip("_")
    if not safe_prefix:
        safe_prefix = "knowledge_engine"
    if not safe_prefix[0].isalpha() and safe_prefix[0] != "_":
        safe_prefix = f"ke_{safe_prefix}"
    safe_prefix = safe_prefix[:200]
    digest = hashlib.sha256(chunk_set_id.encode("utf-8")).hexdigest()[:24]
    return f"{safe_prefix}_{digest}"


def _embedding_text(chunk: DocumentChunk) -> str:
    section = " ".join(chunk.section_path or ())
    return f"{section}\n{chunk.content}".strip()
