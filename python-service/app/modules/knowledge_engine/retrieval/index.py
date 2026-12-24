"""Retrieval index boundary and deterministic in-memory BM25 baseline."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from math import log
import re
from typing import Protocol

from app.core.exceptions import ConflictError
from app.modules.knowledge_engine.schemas import DocumentChunk

BM25_ALGORITHM_VERSION = "1.0.0"
_ASCII_WORD = re.compile(r"[A-Za-z0-9_]+")
_CJK_RUN = re.compile(r"[\u4e00-\u9fff]+")


@dataclass(frozen=True, slots=True)
class RetrievalIndexDescriptor:
    index_version: str
    strategy: str
    chunk_set_id: str
    chunk_config_hash: str
    embedding_model_version: str | None
    embedding_dimension: int | None
    chunk_count: int


@dataclass(frozen=True, slots=True)
class ScoredChunk:
    chunk: DocumentChunk
    score: float


class RetrievalIndex(Protocol):
    descriptor: RetrievalIndexDescriptor | None

    async def build(
        self,
        chunks: tuple[DocumentChunk, ...],
        *,
        index_version: str | None = None,
        embedding_model_version: str | None = None,
    ) -> RetrievalIndexDescriptor: ...

    async def update(
        self,
        chunks: tuple[DocumentChunk, ...],
    ) -> RetrievalIndexDescriptor: ...

    async def rebuild(
        self,
        chunks: tuple[DocumentChunk, ...],
    ) -> RetrievalIndexDescriptor: ...

    async def delete(self) -> None: ...

    async def validate(self) -> bool: ...

    async def search(
        self,
        query: str,
        *,
        course_id: str,
        limit: int,
    ) -> list[ScoredChunk]: ...


class InMemoryBM25Index:
    """Deterministic BM25 index for contracts and local retrieval tests."""

    def __init__(self) -> None:
        self.descriptor: RetrievalIndexDescriptor | None = None
        self._chunks: tuple[DocumentChunk, ...] = ()
        self._tokenized: dict[str, tuple[str, ...]] = {}

    async def build(
        self,
        chunks: tuple[DocumentChunk, ...],
        *,
        index_version: str | None = None,
        embedding_model_version: str | None = None,
    ) -> RetrievalIndexDescriptor:
        chunk_set_ids = {chunk.chunk_set_id for chunk in chunks}
        config_hashes = {chunk.chunk_config_hash for chunk in chunks}
        if len(chunk_set_ids) > 1 or len(config_hashes) > 1:
            raise ValueError("one BM25 index must contain one Chunk Set")
        chunk_set_id = next(iter(chunk_set_ids), "empty")
        chunk_config_hash = next(iter(config_hashes), "empty")
        self._chunks = tuple(chunks)
        self._tokenized = {
            chunk.chunk_id: tokenize(f"{chunk.section_path or ''} {chunk.content}")
            for chunk in chunks
        }
        self.descriptor = RetrievalIndexDescriptor(
            index_version=(
                index_version
                or f"bm25-{BM25_ALGORITHM_VERSION}:{chunk_set_id}"
            ),
            strategy="bm25",
            chunk_set_id=chunk_set_id,
            chunk_config_hash=chunk_config_hash,
            embedding_model_version=embedding_model_version,
            embedding_dimension=None,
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
            embedding_model_version=self.descriptor.embedding_model_version,
        )

    async def rebuild(
        self,
        chunks: tuple[DocumentChunk, ...],
    ) -> RetrievalIndexDescriptor:
        return await self.build(chunks)

    async def delete(self) -> None:
        self.descriptor = None
        self._chunks = ()
        self._tokenized = {}

    async def validate(self) -> bool:
        return self.descriptor is not None

    async def search(
        self,
        query: str,
        *,
        course_id: str,
        limit: int,
    ) -> list[ScoredChunk]:
        if self.descriptor is None:
            raise ConflictError("retrieval index is not built")
        query_tokens = tuple(dict.fromkeys(tokenize(query)))
        candidates = tuple(
            chunk
            for chunk in self._chunks
            if chunk.course_id == course_id
        )
        if not candidates or not query_tokens or limit < 1:
            return []

        average_length = sum(
            len(self._tokenized[chunk.chunk_id]) for chunk in candidates
        ) / len(candidates)
        document_frequency = {
            token: sum(
                token in self._tokenized[chunk.chunk_id]
                for chunk in candidates
            )
            for token in query_tokens
        }
        scored: list[ScoredChunk] = []
        for chunk in candidates:
            frequencies = Counter(self._tokenized[chunk.chunk_id])
            length = len(self._tokenized[chunk.chunk_id])
            score = 0.0
            for token in query_tokens:
                frequency = frequencies[token]
                if frequency == 0:
                    continue
                frequency_in_candidates = document_frequency[token]
                inverse_frequency = log(
                    1
                    + (len(candidates) - frequency_in_candidates + 0.5)
                    / (frequency_in_candidates + 0.5)
                )
                denominator = frequency + 1.5 * (
                    1 - 0.75 + 0.75 * length / average_length
                )
                score += inverse_frequency * (
                    frequency * (1.5 + 1) / denominator
                )
            if score > 0:
                scored.append(ScoredChunk(chunk=chunk, score=score))
        scored.sort(
            key=lambda item: (
                -item.score,
                item.chunk.chunk_index,
                item.chunk.chunk_id,
            )
        )
        return scored[:limit]


def tokenize(text: str) -> tuple[str, ...]:
    """Tokenize ASCII words and CJK runs without an external segmenter."""

    normalized = text.casefold()
    tokens = _ASCII_WORD.findall(normalized)
    for run in _CJK_RUN.findall(normalized):
        tokens.extend(run)
        tokens.extend(run[index : index + 2] for index in range(len(run) - 1))
    return tuple(tokens)
