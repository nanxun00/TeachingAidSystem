"""Rank fusion for independent retrieval channels."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.modules.knowledge_engine.schemas import DocumentChunk
from app.modules.knowledge_engine.retrieval.index import ScoredChunk


@dataclass(frozen=True, slots=True)
class FusedChunk:
    chunk: DocumentChunk
    retrieval_score: float
    channel_scores: dict[str, float]
    channel_ranks: dict[str, int]
    rerank_score: float | None = None


def reciprocal_rank_fusion(
    channels: Mapping[str, Sequence[ScoredChunk]],
    *,
    rrf_k: int,
    weights: Mapping[str, float],
    limit: int,
) -> list[FusedChunk]:
    """Fuse channel ranks with RRF while retaining channel provenance."""

    if rrf_k < 1:
        raise ValueError("rrf_k must be positive")
    if limit < 1:
        return []

    totals: dict[str, float] = {}
    chunks: dict[str, DocumentChunk] = {}
    channel_scores: dict[str, dict[str, float]] = {}
    channel_ranks: dict[str, dict[str, int]] = {}
    for channel, scored_chunks in channels.items():
        weight = weights.get(channel, 1.0)
        if weight <= 0:
            raise ValueError("channel weights must be positive")
        seen: set[str] = set()
        rank = 0
        for scored in scored_chunks:
            chunk_id = scored.chunk.chunk_id
            if chunk_id in seen:
                continue
            seen.add(chunk_id)
            rank += 1
            chunks.setdefault(chunk_id, scored.chunk)
            totals[chunk_id] = totals.get(chunk_id, 0.0) + (
                weight / (rrf_k + rank)
            )
            channel_scores.setdefault(chunk_id, {})[channel] = scored.score
            channel_ranks.setdefault(chunk_id, {})[channel] = rank

    fused = [
        FusedChunk(
            chunk=chunk,
            retrieval_score=totals[chunk_id],
            channel_scores=channel_scores[chunk_id],
            channel_ranks=channel_ranks[chunk_id],
        )
        for chunk_id, chunk in chunks.items()
    ]
    fused.sort(
        key=lambda item: (
            -item.retrieval_score,
            item.chunk.chunk_index,
            item.chunk.chunk_id,
        )
    )
    return fused[:limit]
