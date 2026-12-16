"""In-memory dense vector index for deterministic Retrieval integration tests."""

from __future__ import annotations

from math import sqrt

from app.core.exceptions import ConflictError, ModelUnavailableError
from app.modules.knowledge_engine.schemas import DocumentChunk
from app.modules.knowledge_engine.retrieval.embeddings import EmbeddingGateway
from app.modules.knowledge_engine.retrieval.index import (
    RetrievalIndexDescriptor,
    ScoredChunk,
)


class InMemoryVectorIndex:
    """A Chunk-Set-scoped cosine index with an injected embedding gateway."""

    def __init__(self, embedding_gateway: EmbeddingGateway) -> None:
        self._embedding_gateway = embedding_gateway
        self.descriptor: RetrievalIndexDescriptor | None = None
        self._chunks: tuple[DocumentChunk, ...] = ()
        self._vectors: dict[str, tuple[float, ...]] = {}

    async def build(
        self,
        chunks: tuple[DocumentChunk, ...],
        *,
        index_version: str | None = None,
        embedding_model_version: str | None = None,
    ) -> RetrievalIndexDescriptor:
        chunk_set_id, chunk_config_hash = _validate_chunk_set(chunks)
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
        self._chunks = tuple(chunks)
        self._vectors = {
            chunk.chunk_id: vector
            for chunk, vector in zip(chunks, batch.vectors, strict=True)
        }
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
        return await self.build(
            chunks,
            index_version=self.descriptor.index_version,
            embedding_model_version=(
                self.descriptor.embedding_model_version
            ),
        )

    async def rebuild(
        self,
        chunks: tuple[DocumentChunk, ...],
    ) -> RetrievalIndexDescriptor:
        return await self.build(chunks)

    async def delete(self) -> None:
        self.descriptor = None
        self._chunks = ()
        self._vectors = {}

    async def validate(self) -> bool:
        descriptor = self.descriptor
        if descriptor is None:
            return False
        if (
            descriptor.embedding_model_version is None
            or descriptor.embedding_dimension is None
            or descriptor.chunk_count != len(self._chunks)
            or set(self._vectors) != {
                chunk.chunk_id
                for chunk in self._chunks
            }
        ):
            return False
        if any(
            len(vector) != descriptor.embedding_dimension
            for vector in self._vectors.values()
        ):
            return False
        return all(
            chunk.chunk_set_id == descriptor.chunk_set_id
            and chunk.chunk_config_hash == descriptor.chunk_config_hash
            for chunk in self._chunks
        )

    async def search(
        self,
        query: str,
        *,
        course_id: str,
        limit: int,
    ) -> list[ScoredChunk]:
        if not await self.validate() or self.descriptor is None:
            raise ConflictError("retrieval index is not built")
        if limit < 1:
            return []
        batch = await self._embedding_gateway.embed((query,))
        if (
            batch.model_version != self.descriptor.embedding_model_version
            or batch.dimension != self.descriptor.embedding_dimension
        ):
            raise ModelUnavailableError()
        query_vector = batch.vectors[0]
        scored = [
            ScoredChunk(
                chunk=chunk,
                score=_cosine(query_vector, self._vectors[chunk.chunk_id]),
            )
            for chunk in self._chunks
            if chunk.course_id == course_id
        ]
        scored = [candidate for candidate in scored if candidate.score > 0]
        scored.sort(
            key=lambda item: (
                -item.score,
                item.chunk.chunk_index,
                item.chunk.chunk_id,
            )
        )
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


def _embedding_text(chunk: DocumentChunk) -> str:
    section = " ".join(chunk.section_path or ())
    return f"{section}\n{chunk.content}".strip()


def _cosine(
    left: tuple[float, ...],
    right: tuple[float, ...],
) -> float:
    numerator = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = sqrt(sum(value * value for value in left))
    right_norm = sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return numerator / (left_norm * right_norm)
