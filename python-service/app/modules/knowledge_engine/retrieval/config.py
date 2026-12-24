"""Retrieval configuration and Top-K bounds."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RetrievalConfig:
    """Configurable retrieval limits with no request-level hardcoded K."""

    default_top_k: int = 10
    min_top_k: int = 1
    max_top_k: int = 50
    candidate_multiplier: int = 4
    max_candidate_multiplier: int = 20
    candidate_expansion_factor: int = 2
    rrf_k: int = 60
    bm25_weight: float = 1.0
    dense_weight: float = 1.0
    rerank_enabled: bool = False

    def __post_init__(self) -> None:
        if self.min_top_k < 1:
            raise ValueError("min_top_k must be positive")
        if self.max_top_k < self.min_top_k:
            raise ValueError("max_top_k must be >= min_top_k")
        if not self.min_top_k <= self.default_top_k <= self.max_top_k:
            raise ValueError("default_top_k must be within configured bounds")
        if self.candidate_multiplier < 1:
            raise ValueError("candidate_multiplier must be positive")
        if self.max_candidate_multiplier < self.candidate_multiplier:
            raise ValueError(
                "max_candidate_multiplier must be >= candidate_multiplier"
            )
        if self.candidate_expansion_factor < 2:
            raise ValueError("candidate_expansion_factor must be >= 2")
        if self.rrf_k < 1:
            raise ValueError("rrf_k must be positive")
        if self.bm25_weight <= 0 or self.dense_weight <= 0:
            raise ValueError("retrieval channel weights must be positive")

    def resolve_top_k(self, top_k: int | None) -> int:
        value = self.default_top_k if top_k is None else top_k
        if not self.min_top_k <= value <= self.max_top_k:
            raise ValueError(
                f"top_k must be between {self.min_top_k} and {self.max_top_k}"
            )
        return value

    def candidate_limit(self, top_k: int) -> int:
        return top_k * self.candidate_multiplier

    def candidate_limits(self, top_k: int) -> tuple[int, ...]:
        limit = self.candidate_limit(top_k)
        maximum = top_k * self.max_candidate_multiplier
        limits: list[int] = []
        while True:
            current = min(limit, maximum)
            limits.append(current)
            if current == maximum:
                return tuple(limits)
            limit *= self.candidate_expansion_factor
