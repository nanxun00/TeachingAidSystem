"""Milvus staging and alias contract without deployment-specific SDK details."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Protocol

from app.contracts.resources import ResourceVersion
from app.core.exceptions import ConflictError
from app.modules.knowledge_engine.schemas import DocumentChunk
from app.modules.knowledge_engine.retrieval.embeddings import (
    EmbeddingGateway,
)
from app.modules.knowledge_engine.retrieval.source import (
    ChunkSetSnapshot,
    validate_chunk_set_snapshot,
)


@dataclass(frozen=True, slots=True)
class MilvusVectorRecord:
    chunk_id: str
    course_id: str
    resource_id: str
    resource_version: ResourceVersion
    chunk_set_id: str
    chunk_config_hash: str
    embedding_model_version: str
    vector: tuple[float, ...]
    chunk: DocumentChunk | None = None


@dataclass(frozen=True, slots=True)
class StagedMilvusIndex:
    alias: str
    collection_name: str
    previous_collection: str | None
    chunk_set_id: str
    embedding_model_version: str
    dimension: int
    chunk_count: int


class MilvusClient(Protocol):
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

    async def fetch_records(
        self,
        collection_name: str,
    ) -> tuple[MilvusVectorRecord, ...]: ...

    async def resolve_alias(self, alias: str) -> str | None: ...

    async def switch_alias(
        self,
        alias: str,
        collection_name: str | None,
    ) -> None: ...

    async def drop_collection(self, collection_name: str) -> None: ...


class MilvusIndexPublisher:
    """Stages vectors and switches aliases only after validation."""

    def __init__(
        self,
        *,
        client: MilvusClient,
        embedding_gateway: EmbeddingGateway,
    ) -> None:
        self._client = client
        self._embedding_gateway = embedding_gateway

    async def stage(
        self,
        snapshot: ChunkSetSnapshot,
        *,
        alias: str,
        collection_name: str,
    ) -> StagedMilvusIndex:
        validate_chunk_set_snapshot(snapshot)
        if not snapshot.chunks:
            raise ConflictError("cannot stage an empty chunk set")
        batch = await self._embedding_gateway.embed(
            tuple(
                _embedding_text(chunk.content, chunk.section_path)
                for chunk in snapshot.chunks
            )
        )
        if len(batch.vectors) != len(snapshot.chunks):
            raise ConflictError("embedding count does not match chunk count")
        previous_collection = await self._client.resolve_alias(alias)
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
                snapshot.chunks,
                batch.vectors,
                strict=True,
            )
        )
        try:
            await self._client.create_collection(
                collection_name,
                dimension=batch.dimension,
            )
            await self._client.upsert_records(collection_name, records)
        except Exception:
            await self._client.drop_collection(collection_name)
            raise
        return StagedMilvusIndex(
            alias=alias,
            collection_name=collection_name,
            previous_collection=previous_collection,
            chunk_set_id=snapshot.chunk_set.chunk_set_id,
            embedding_model_version=batch.model_version,
            dimension=batch.dimension,
            chunk_count=len(records),
        )

    async def promote(self, staged: StagedMilvusIndex) -> str | None:
        try:
            await self._validate_staged(staged)
            current = await self._client.resolve_alias(staged.alias)
            if current != staged.previous_collection:
                raise ConflictError("alias changed during staging")
            await self._client.switch_alias(
                staged.alias,
                staged.collection_name,
            )
        except Exception:
            await self._client.drop_collection(staged.collection_name)
            raise
        return staged.previous_collection

    async def rollback(
        self,
        *,
        alias: str,
        previous_collection: str | None,
    ) -> None:
        await self._client.switch_alias(alias, previous_collection)

    async def delete(
        self,
        collection_name: str,
        *,
        alias: str,
    ) -> None:
        if await self._client.resolve_alias(alias) == collection_name:
            raise ConflictError("cannot delete an active collection")
        await self._client.drop_collection(collection_name)

    async def _validate_staged(self, staged: StagedMilvusIndex) -> None:
        records = await self._client.fetch_records(staged.collection_name)
        if len(records) != staged.chunk_count:
            raise ConflictError("staged collection chunk count mismatch")
        if len({record.chunk_id for record in records}) != len(records):
            raise ConflictError("staged collection has duplicate chunk ids")
        if any(
            record.chunk_set_id != staged.chunk_set_id
            or record.embedding_model_version
            != staged.embedding_model_version
            or len(record.vector) != staged.dimension
            or any(not isfinite(value) for value in record.vector)
            for record in records
        ):
            raise ConflictError("staged vector dimension or metadata mismatch")


def _embedding_text(
    content: str,
    section_path: list[str] | None,
) -> str:
    section = " ".join(section_path or ())
    return f"{section}\n{content}".strip()
