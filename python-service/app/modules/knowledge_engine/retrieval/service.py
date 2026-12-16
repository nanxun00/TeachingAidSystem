"""Application service for course knowledge retrieval."""

from __future__ import annotations

from collections.abc import Callable
import hashlib
from math import isfinite
import time
from uuid import uuid4

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import RetrievalResult as PublicRetrievalResult
from app.core.exceptions import (
    AuthorizationError,
    ConflictError,
    DependencyUnavailableError,
    ModelUnavailableError,
    ValidationError,
)
from app.modules.knowledge_engine.schemas import (
    DetailedRetrievalResult,
    RetrievalChannelHit,
    RetrievalEvidence,
    RetrievalFilters,
)
from app.modules.knowledge_engine.retrieval.access import (
    RetrievalAccessPolicy,
)
from app.modules.knowledge_engine.retrieval.catalog import (
    CourseIndexDescriptor,
    CourseIndexCatalog,
)
from app.modules.knowledge_engine.retrieval.config import RetrievalConfig
from app.modules.knowledge_engine.retrieval.diagnostics import (
    RetrievalDiagnostics,
)
from app.modules.knowledge_engine.retrieval.fusion import (
    FusedChunk,
    reciprocal_rank_fusion,
)
from app.modules.knowledge_engine.retrieval.index import (
    RetrievalIndexDescriptor,
    RetrievalIndex,
    ScoredChunk,
)
from app.modules.knowledge_engine.retrieval.rerank import (
    Reranker,
    RerankUnavailableError,
)


class RetrievalApplicationService:
    """Runs authorized retrieval and packages traceable evidence."""

    def __init__(
        self,
        *,
        index: RetrievalIndex | None = None,
        dense_index: RetrievalIndex | None = None,
        course_index: CourseIndexCatalog | None = None,
        access_policy: RetrievalAccessPolicy | None = None,
        config: RetrievalConfig | None = None,
        reranker: Reranker | None = None,
        diagnostics_sink: Callable[[RetrievalDiagnostics], None] | None = None,
        trace_id_factory: Callable[[], str] | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        if course_index is not None:
            if index is not None or dense_index is not None:
                raise ValueError(
                    "use either one index pair or a course index catalog"
                )
        elif index is None:
            raise ValueError("a lexical index or course index is required")
        self._index = index
        self._dense_index = dense_index
        self._course_index = course_index
        self._access_policy = access_policy
        self._config = config or RetrievalConfig()
        self._reranker = reranker
        self._diagnostics_sink = diagnostics_sink
        self._trace_id_factory = trace_id_factory or (
            lambda: str(uuid4())
        )
        self._clock = clock or time.monotonic

    async def search(
        self,
        query: str,
        *,
        course_id: str,
        principal: VerifiedUserContext,
        top_k: int | None = None,
        resource_ids: list[str] | None = None,
        filters: dict[str, object] | None = None,
    ) -> PublicRetrievalResult:
        """Return the unchanged public RetrievalResult DTO."""

        if filters:
            raise ValidationError("retrieval does not support these filters")
        detailed = await self.search_detailed(
            query,
            course_id=course_id,
            principal=principal,
            top_k=top_k,
            resource_ids=resource_ids,
        )
        return detailed.to_public_result()

    async def search_detailed(
        self,
        query: str,
        *,
        course_id: str,
        principal: VerifiedUserContext,
        top_k: int | None = None,
        resource_ids: list[str] | None = None,
        filters: RetrievalFilters | None = None,
    ) -> DetailedRetrievalResult:
        """Return A-owned evidence with channel, version and source details."""

        if not query.strip():
            raise ValidationError("query must be non-empty")
        if not course_id.strip():
            raise ValidationError("course_id must be non-empty")
        try:
            resolved_top_k = self._config.resolve_top_k(top_k)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        policy = self._access_policy
        if policy is None:
            raise AuthorizationError(
                "retrieval access policy is not configured"
            )
        await policy.ensure_can_search_course(principal, course_id)
        started = self._clock()
        trace_id = self._trace_id_factory()

        course_descriptor: CourseIndexDescriptor | None = None
        dense_descriptor: RetrievalIndexDescriptor | None = None
        descriptor: RetrievalIndexDescriptor | None = None
        if self._course_index is not None:
            course_descriptor = await self._course_index.descriptor(course_id)
            if course_descriptor is None:
                raise ConflictError("course index is not built")
        else:
            index = self._index
            assert index is not None
            descriptor = index.descriptor
            if descriptor is None:
                raise ConflictError("retrieval index is not built")
            if not await index.validate():
                raise ConflictError("retrieval index is invalid")
            if self._dense_index is not None:
                dense_descriptor = self._dense_index.descriptor
                if dense_descriptor is None:
                    raise ConflictError("dense retrieval index is not built")
                _ensure_index_pair_compatible(descriptor, dense_descriptor)
                if not await self._dense_index.validate():
                    raise ConflictError("dense retrieval index is invalid")

        warnings: list[str] = []
        allowed_resources = (
            None
            if resource_ids is None
            else set(resource_ids)
        )
        limits = self._config.candidate_limits(resolved_top_k)
        effective_limit = limits[0]
        authorized_ids: set[str] = set()
        bm25_authorized: list[ScoredChunk] = []
        dense_authorized: list[ScoredChunk] = []
        raw_candidate_count = 0
        for effective_limit in limits:
            if self._course_index is not None:
                channels = await self._course_index.search_channels(
                    query,
                    course_id=course_id,
                    limit=effective_limit,
                    rrf_k=self._config.rrf_k,
                )
                bm25_candidates = channels.bm25
                dense_candidates = channels.dense
            else:
                assert index is not None
                bm25_candidates = await index.search(
                    query,
                    course_id=course_id,
                    limit=effective_limit,
                )
                dense_candidates = []
                if self._dense_index is not None:
                    dense_candidates = await self._dense_index.search(
                        query,
                        course_id=course_id,
                        limit=effective_limit,
                    )
            all_candidates = _deduplicate_candidates(
                (*bm25_candidates, *dense_candidates)
            )
            raw_candidate_count = len(all_candidates)
            authorized = await policy.filter_chunks(
                principal,
                course_id,
                tuple(
                    candidate.chunk
                    for candidate in all_candidates
                ),
            )
            if filters is not None:
                authorized = tuple(
                    chunk for chunk in authorized if filters.allows(chunk)
                )
            authorized_ids = {
                chunk.chunk_id
                for chunk in authorized
            }
            if allowed_resources is not None:
                authorized_ids = {
                    chunk.chunk_id
                    for chunk in authorized
                    if chunk.resource_id in allowed_resources
                }
            bm25_authorized = _filter_candidates(
                bm25_candidates,
                authorized_ids,
            )
            dense_authorized = _filter_candidates(
                dense_candidates,
                authorized_ids,
            )
            if (
                len(authorized_ids) >= resolved_top_k
                or raw_candidate_count < effective_limit
            ):
                break

        if effective_limit > limits[0]:
            warnings.append("CANDIDATE_RECALL_EXPANDED")
        if (
            len(authorized_ids) < resolved_top_k
            and effective_limit == limits[-1]
            and raw_candidate_count >= effective_limit
        ):
            warnings.append("CANDIDATE_RECALL_EXHAUSTED")

        candidate_limit = effective_limit
        if course_descriptor is not None:
            ranked = reciprocal_rank_fusion(
                {
                    "bm25": bm25_authorized,
                    "dense": dense_authorized,
                },
                rrf_k=self._config.rrf_k,
                weights={
                    "bm25": self._config.bm25_weight,
                    "dense": self._config.dense_weight,
                },
                limit=candidate_limit,
            )
            strategy = "hybrid-rrf-multi-chunkset"
            index_version = course_descriptor.index_version
            embedding_model_version = (
                course_descriptor.embedding_model_version
            )
        elif dense_descriptor is None:
            assert descriptor is not None
            ranked = [
                FusedChunk(
                    chunk=candidate.chunk,
                    retrieval_score=candidate.score,
                    channel_scores={"bm25": candidate.score},
                    channel_ranks={"bm25": rank},
                )
                for rank, candidate in enumerate(
                    bm25_authorized,
                    start=1,
                )
            ][:candidate_limit]
            strategy = descriptor.strategy
            index_version = descriptor.index_version
            embedding_model_version = descriptor.embedding_model_version
        else:
            ranked = reciprocal_rank_fusion(
                {
                    "bm25": bm25_authorized,
                    "dense": dense_authorized,
                },
                rrf_k=self._config.rrf_k,
                weights={
                    "bm25": self._config.bm25_weight,
                    "dense": self._config.dense_weight,
                },
                limit=candidate_limit,
            )
            strategy = "hybrid-rrf"
            index_version = (
                f"hybrid-rrf-v1:{descriptor.index_version}+"
                f"{dense_descriptor.index_version}"
            )
            embedding_model_version = (
                dense_descriptor.embedding_model_version
            )

        rerank_scores: dict[str, float] = {}
        rerank_attempted = False
        rerank_succeeded = False
        if self._config.rerank_enabled and ranked:
            rerank_attempted = True
            reranked = await self._try_rerank(
                query,
                ranked,
                resolved_top_k=resolved_top_k,
                warnings=warnings,
            )
            if reranked is not None:
                rerank_succeeded = True
                ranked = reranked
                rerank_scores = {
                    item.chunk.chunk_id: item.rerank_score
                    for item in ranked
                    if item.rerank_score is not None
                }
                strategy = f"{strategy}+rerank"
            else:
                ranked = ranked[:resolved_top_k]
        else:
            ranked = ranked[:resolved_top_k]

        evidences = [
            RetrievalEvidence(
                resource_id=item.chunk.resource_id,
                resource_version=item.chunk.resource_version,
                chunk_id=item.chunk.chunk_id,
                content=item.chunk.content,
                source_locator=item.chunk.source_locator,
                course_id=course_id,
                chapter_id=item.chunk.chapter_id,
                evidence_id=_stable_id(
                    "evidence",
                    trace_id,
                    item.chunk.chunk_id,
                    str(rank),
                ),
                retrieval_score=item.retrieval_score,
                rerank_score=rerank_scores.get(item.chunk.chunk_id),
                rank=rank,
                retrieval_trace_id=trace_id,
                chunk_set_id=item.chunk.chunk_set_id,
                section_path=item.chunk.section_path,
                channel_hits=[
                    RetrievalChannelHit(
                        channel=channel,
                        score=item.channel_scores.get(channel),
                        rank=channel_rank,
                    )
                    for channel, channel_rank in (
                        ("bm25", item.channel_ranks.get("bm25")),
                        ("dense", item.channel_ranks.get("dense")),
                    )
                    if channel_rank is not None
                ],
            )
            for rank, item in enumerate(ranked, start=1)
        ]
        elapsed_ms = max(0.0, (self._clock() - started) * 1000)
        result = DetailedRetrievalResult(
            query=query,
            course_id=course_id,
            evidences=evidences,
            strategy=strategy,
            index_version=index_version,
            embedding_model_version=embedding_model_version,
            duration_ms=int(elapsed_ms),
            warnings=warnings,
        )
        if self._diagnostics_sink is not None:
            self._diagnostics_sink(
                RetrievalDiagnostics(
                    trace_id=trace_id,
                    course_id=course_id,
                    strategy=strategy,
                    requested_top_k=resolved_top_k,
                    initial_candidate_limit=limits[0],
                    final_candidate_limit=effective_limit,
                    expansion_count=limits.index(effective_limit),
                    raw_candidate_count=raw_candidate_count,
                    authorized_candidate_count=len(authorized_ids),
                    bm25_candidate_count=len(bm25_candidates),
                    dense_candidate_count=len(dense_candidates),
                    rerank_attempted=rerank_attempted,
                    rerank_succeeded=rerank_succeeded,
                    duration_ms=elapsed_ms,
                    warnings=tuple(warnings),
                )
            )
        return result

    async def _try_rerank(
        self,
        query: str,
        ranked: list[FusedChunk],
        *,
        resolved_top_k: int,
        warnings: list[str],
    ) -> list[FusedChunk] | None:
        if not ranked:
            return []
        reranker = self._reranker
        if reranker is None:
            warnings.append("RERANK_UNAVAILABLE")
            return None
        candidates = tuple(item.chunk for item in ranked)
        try:
            hits = await reranker.rerank(
                query,
                candidates,
                limit=min(len(candidates), resolved_top_k),
            )
        except (
            RerankUnavailableError,
            ModelUnavailableError,
            DependencyUnavailableError,
        ):
            warnings.append("RERANK_UNAVAILABLE")
            return None
        by_chunk_id = {
            item.chunk.chunk_id: item
            for item in ranked
        }
        selected: list[FusedChunk] = []
        seen: set[str] = set()
        for hit in hits:
            if (
                hit.chunk.chunk_id in seen
                or hit.chunk.chunk_id not in by_chunk_id
                or not isfinite(hit.score)
            ):
                continue
            seen.add(hit.chunk.chunk_id)
            original = by_chunk_id[hit.chunk.chunk_id]
            selected.append(
                FusedChunk(
                    chunk=original.chunk,
                    retrieval_score=original.retrieval_score,
                    channel_scores=original.channel_scores,
                    channel_ranks=original.channel_ranks,
                    rerank_score=hit.score,
                )
            )
            if len(selected) == resolved_top_k:
                break
        if not selected:
            warnings.append("RERANK_UNAVAILABLE")
            return None
        return selected


def _deduplicate_candidates(
    candidates: tuple[ScoredChunk, ...],
) -> list[ScoredChunk]:
    deduplicated: list[ScoredChunk] = []
    seen: set[str] = set()
    for candidate in candidates:
        if candidate.chunk.chunk_id in seen:
            continue
        seen.add(candidate.chunk.chunk_id)
        deduplicated.append(candidate)
    return deduplicated


def _filter_candidates(
    candidates: list[ScoredChunk],
    authorized_ids: set[str],
) -> list[ScoredChunk]:
    return [
        candidate
        for candidate in candidates
        if candidate.chunk.chunk_id in authorized_ids
    ]


def _ensure_index_pair_compatible(
    lexical: RetrievalIndexDescriptor,
    dense: RetrievalIndexDescriptor,
) -> None:
    if (
        lexical.strategy != "bm25"
        or dense.strategy != "dense"
        or lexical.chunk_set_id != dense.chunk_set_id
        or lexical.chunk_config_hash != dense.chunk_config_hash
        or lexical.chunk_count != dense.chunk_count
        or dense.embedding_model_version is None
        or dense.embedding_dimension is None
    ):
        raise ConflictError(
            "dense and lexical indexes target different Chunk Sets"
        )


def _stable_id(prefix: str, *parts: str) -> str:
    digest = hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()
    return f"{prefix}-{digest[:32]}"
