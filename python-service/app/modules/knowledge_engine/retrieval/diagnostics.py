"""Internal Retrieval diagnostics that do not alter public result contracts."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RetrievalDiagnostics:
    trace_id: str
    course_id: str
    strategy: str
    requested_top_k: int
    initial_candidate_limit: int
    final_candidate_limit: int
    expansion_count: int
    raw_candidate_count: int
    authorized_candidate_count: int
    bm25_candidate_count: int
    dense_candidate_count: int
    rerank_attempted: bool
    rerank_succeeded: bool
    duration_ms: float
    warnings: tuple[str, ...]
