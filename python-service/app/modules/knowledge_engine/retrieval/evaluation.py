"""Fixed-dataset quality and latency evaluation for Retrieval."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import json
from math import ceil
from pathlib import Path
import time
from typing import Protocol

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ResourceVersion, RetrievalResult
from app.modules.knowledge_engine.retrieval.rerank import (
    RerankCostTracker,
    RerankUsage,
)


class RetrievalSearch(Protocol):
    async def search(
        self,
        query: str,
        *,
        course_id: str,
        principal: VerifiedUserContext,
        top_k: int | None = None,
    ) -> RetrievalResult: ...


@dataclass(frozen=True, slots=True)
class EvaluationCase:
    dataset_version: str
    case_id: str
    question: str
    relevant_chunk_ids: tuple[str, ...]
    chunk_id: str
    content: str
    resource_id: str
    resource_version: ResourceVersion
    page: int


@dataclass(frozen=True, slots=True)
class EvaluationFailure:
    case_id: str
    question: str
    relevant_chunk_ids: tuple[str, ...]
    retrieved_chunk_ids: tuple[str, ...]
    recall: float
    reciprocal_rank: float
    source_correct: bool


@dataclass(frozen=True, slots=True)
class RetrievalEvaluationReport:
    dataset_version: str
    case_count: int
    top_k: int
    recall_at_k: float
    mrr_at_k: float
    citation_accuracy: float
    p50_latency_ms: float
    p95_latency_ms: float
    warnings: tuple[str, ...]
    failures: tuple[EvaluationFailure, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "datasetVersion": self.dataset_version,
            "caseCount": self.case_count,
            "topK": self.top_k,
            "recallAtK": self.recall_at_k,
            "mrrAtK": self.mrr_at_k,
            "citationAccuracy": self.citation_accuracy,
            "p50LatencyMs": self.p50_latency_ms,
            "p95LatencyMs": self.p95_latency_ms,
            "warnings": list(self.warnings),
            "failures": [
                {
                    "caseId": failure.case_id,
                    "question": failure.question,
                    "relevantChunkIds": list(
                        failure.relevant_chunk_ids
                    ),
                    "retrievedChunkIds": list(
                        failure.retrieved_chunk_ids
                    ),
                    "recall": failure.recall,
                    "reciprocalRank": failure.reciprocal_rank,
                    "sourceCorrect": failure.source_correct,
                }
                for failure in self.failures
            ],
        }


@dataclass(frozen=True, slots=True)
class RetrievalEvaluationVariant:
    name: str
    report: RetrievalEvaluationReport
    rerank_usage: RerankUsage | None = None


@dataclass(frozen=True, slots=True)
class RetrievalEvaluationComparison:
    variants: tuple[RetrievalEvaluationVariant, ...]


def load_evaluation_cases(path: str | Path) -> tuple[EvaluationCase, ...]:
    payload = json.loads(
        Path(path).read_text(encoding="utf-8")
    )
    if not isinstance(payload, dict):
        raise ValueError("evaluation dataset must be an object")
    raw_cases = payload.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise ValueError("evaluation dataset requires cases")
    dataset_version = _required_str(payload, "version")
    return tuple(
        _parse_case(raw, dataset_version=dataset_version)
        for raw in raw_cases
    )


async def evaluate_retrieval(
    search: RetrievalSearch,
    cases: tuple[EvaluationCase, ...],
    *,
    principal: VerifiedUserContext,
    course_id: str,
    top_k: int,
    latency_clock=time.perf_counter,
) -> RetrievalEvaluationReport:
    if not cases:
        raise ValueError("evaluation requires at least one case")
    if top_k < 1:
        raise ValueError("top_k must be positive")

    recalls: list[float] = []
    reciprocal_ranks: list[float] = []
    source_results: list[bool] = []
    latencies_ms: list[float] = []
    warnings: set[str] = set()
    failures: list[EvaluationFailure] = []
    for case in cases:
        started = latency_clock()
        result = await search.search(
            case.question,
            course_id=course_id,
            principal=principal,
            top_k=top_k,
        )
        latencies_ms.append(
            max(0.0, (latency_clock() - started) * 1000)
        )
        warnings.update(result.warnings)

        relevant = set(case.relevant_chunk_ids)
        retrieved = [evidence.chunk_id for evidence in result.evidences]
        found = relevant.intersection(retrieved)
        recall = len(found) / len(relevant)
        reciprocal_rank = 0.0
        for rank, chunk_id in enumerate(retrieved, start=1):
            if chunk_id in relevant:
                reciprocal_rank = 1.0 / rank
                break
        source_correct = any(
            evidence.chunk_id in relevant
            and evidence.resource_id == case.resource_id
            and evidence.resource_version == case.resource_version
            and type(evidence.resource_version)
            is type(case.resource_version)
            and evidence.source_locator.page_start == case.page
            and evidence.source_locator.page_end == case.page
            for evidence in result.evidences
        )
        recalls.append(recall)
        reciprocal_ranks.append(reciprocal_rank)
        source_results.append(source_correct)
        if recall < 1 or reciprocal_rank == 0 or not source_correct:
            failures.append(
                EvaluationFailure(
                    case_id=case.case_id,
                    question=case.question,
                    relevant_chunk_ids=case.relevant_chunk_ids,
                    retrieved_chunk_ids=tuple(retrieved),
                    recall=recall,
                    reciprocal_rank=reciprocal_rank,
                    source_correct=source_correct,
                )
            )

    return RetrievalEvaluationReport(
        dataset_version=_dataset_version(cases),
        case_count=len(cases),
        top_k=top_k,
        recall_at_k=_mean(recalls),
        mrr_at_k=_mean(reciprocal_ranks),
        citation_accuracy=_mean(
            [1.0 if result else 0.0 for result in source_results]
        ),
        p50_latency_ms=_percentile(latencies_ms, 50),
        p95_latency_ms=_percentile(latencies_ms, 95),
        warnings=tuple(sorted(warnings)),
        failures=tuple(failures),
    )


async def evaluate_retrieval_variants(
    variants: Mapping[str, RetrievalSearch],
    cases: tuple[EvaluationCase, ...],
    *,
    principal: VerifiedUserContext,
    course_id: str,
    top_k: int,
    rerank_cost_trackers: Mapping[str, RerankCostTracker] | None = None,
    latency_clock=time.perf_counter,
) -> RetrievalEvaluationComparison:
    """Evaluate comparable strategies against the same fixed dataset."""

    if not variants:
        raise ValueError("at least one retrieval variant is required")
    cost_trackers = dict(rerank_cost_trackers or {})
    unknown_trackers = set(cost_trackers).difference(variants)
    if unknown_trackers:
        raise ValueError("rerank cost tracker has no matching variant")
    results: list[RetrievalEvaluationVariant] = []
    for name, search in variants.items():
        if not name.strip():
            raise ValueError("retrieval variant name must be non-empty")
        tracker = cost_trackers.get(name)
        if tracker is not None:
            tracker.reset()
        report = await evaluate_retrieval(
            search,
            cases,
            principal=principal,
            course_id=course_id,
            top_k=top_k,
            latency_clock=latency_clock,
        )
        results.append(
            RetrievalEvaluationVariant(
                name=name,
                report=report,
                rerank_usage=tracker.usage if tracker is not None else None,
            )
        )
    return RetrievalEvaluationComparison(variants=tuple(results))


def _parse_case(
    raw: object,
    *,
    dataset_version: str,
) -> EvaluationCase:
    if not isinstance(raw, dict):
        raise ValueError("evaluation case must be an object")
    chunk = raw.get("chunk")
    relevant = raw.get("relevant_chunk_ids")
    if not isinstance(chunk, dict):
        raise ValueError("evaluation case requires chunk")
    if (
        not isinstance(relevant, list)
        or not relevant
        or not all(isinstance(value, str) and value for value in relevant)
    ):
        raise ValueError("evaluation case requires relevant Chunk IDs")
    case_id = _required_str(raw, "case_id")
    question = _required_str(raw, "question")
    resource_version = chunk.get("resource_version")
    if (
        isinstance(resource_version, bool)
        or not isinstance(resource_version, (str, int))
        or resource_version == ""
    ):
        raise ValueError("case resource_version must be a string or integer")
    page = chunk.get("page")
    if isinstance(page, bool) or not isinstance(page, int) or page < 1:
        raise ValueError("case page must be positive")
    return EvaluationCase(
        dataset_version=dataset_version,
        case_id=case_id,
        question=question,
        relevant_chunk_ids=tuple(relevant),
        chunk_id=_required_str(chunk, "chunk_id"),
        content=_required_str(chunk, "content"),
        resource_id=_required_str(chunk, "resource_id"),
        resource_version=resource_version,
        page=page,
    )


def _required_str(value: dict[str, object], key: str) -> str:
    item = value.get(key)
    if not isinstance(item, str) or not item.strip():
        raise ValueError(f"{key} must be a non-empty string")
    return item


def _dataset_version(cases: tuple[EvaluationCase, ...]) -> str:
    versions = {case.dataset_version for case in cases}
    if len(versions) != 1:
        raise ValueError("evaluation cases must use one dataset version")
    return next(iter(versions))


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def _percentile(values: list[float], percentile: int) -> float:
    ordered = sorted(values)
    index = max(0, ceil(percentile / 100 * len(ordered)) - 1)
    return ordered[index]
