"""Optional reranking boundary, kept separate from RRF fusion."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from app.modules.knowledge_engine.schemas import DocumentChunk


class RerankUnavailableError(Exception):
    """The configured reranker cannot score candidates for this request."""


@dataclass(frozen=True, slots=True)
class RerankUsage:
    calls: int
    candidate_count: int
    input_characters: int
    estimated_cost: float | None


@dataclass(frozen=True, slots=True)
class RerankHit:
    chunk: DocumentChunk
    score: float


class Reranker(Protocol):
    async def rerank(
        self,
        query: str,
        candidates: tuple[DocumentChunk, ...],
        *,
        limit: int,
    ) -> list[RerankHit]: ...


class RerankCostTracker:
    """Adds provider-independent rerank usage accounting."""

    def __init__(
        self,
        reranker: Reranker,
        *,
        cost_per_million_input_chars: float | None = None,
    ) -> None:
        if (
            cost_per_million_input_chars is not None
            and cost_per_million_input_chars < 0
        ):
            raise ValueError(
                "cost_per_million_input_chars must be non-negative"
            )
        self._reranker = reranker
        self._cost_per_million = cost_per_million_input_chars
        self.reset()

    def reset(self) -> None:
        self._calls = 0
        self._candidate_count = 0
        self._input_characters = 0

    @property
    def usage(self) -> RerankUsage:
        estimated_cost = None
        if self._cost_per_million is not None:
            estimated_cost = (
                self._input_characters
                / 1_000_000
                * self._cost_per_million
            )
        return RerankUsage(
            calls=self._calls,
            candidate_count=self._candidate_count,
            input_characters=self._input_characters,
            estimated_cost=estimated_cost,
        )

    async def rerank(
        self,
        query: str,
        candidates: tuple[DocumentChunk, ...],
        *,
        limit: int,
    ) -> list[RerankHit]:
        self._calls += 1
        self._candidate_count += len(candidates)
        self._input_characters += len(query) + sum(
            len(candidate.content)
            for candidate in candidates
        )
        return await self._reranker.rerank(
            query,
            candidates,
            limit=limit,
        )
