"""Tests for dense/BM25 fusion and optional reranking."""

import asyncio
from datetime import UTC, datetime

import pytest

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import SourceLocator
from app.modules.knowledge_engine.schemas import DocumentChunk
from app.core.exceptions import AuthorizationError
from app.modules.knowledge_engine.retrieval.config import RetrievalConfig
from app.modules.knowledge_engine.retrieval.embeddings import (
    FakeEmbeddingGateway,
)
from app.modules.knowledge_engine.retrieval.fusion import (
    reciprocal_rank_fusion,
)
from app.modules.knowledge_engine.retrieval.index import (
    InMemoryBM25Index,
    ScoredChunk,
)
from app.modules.knowledge_engine.retrieval.rerank import (
    RerankCostTracker,
    RerankHit,
    RerankUnavailableError,
)
from app.modules.knowledge_engine.retrieval.service import (
    RetrievalApplicationService,
)
from app.modules.knowledge_engine.retrieval.vector_index import (
    InMemoryVectorIndex,
)


CREATED_AT = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="student-1",
        roles=("student",),
        permissions=("resource:read",),
        tenant_id="tenant-a",
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT.replace(year=2027),
        request_id="request-hybrid",
        session_id=None,
    )


def make_chunk(
    chunk_id: str,
    content: str,
    chunk_index: int,
) -> DocumentChunk:
    return DocumentChunk(
        chunk_id=chunk_id,
        chunk_set_id="chunkset-hybrid",
        chunk_config_hash="config-hybrid",
        document_id="doc-hybrid",
        resource_id="resource-hybrid",
        resource_version=2,
        course_id="course-2026",
        chapter_id="chapter-hybrid",
        parent_chunk_id=None,
        chunk_index=chunk_index,
        content=content,
        content_hash=f"sha256:{chunk_id}",
        section_path=["树"],
        source_locator=SourceLocator(
            page_start=chunk_index + 1,
            page_end=chunk_index + 1,
            paragraph_index=chunk_index,
        ),
        chunker_name="text-window",
        chunker_version="1.0.0",
        metadata=None,
        created_at=CREATED_AT,
    )


class AllowAllPolicy:
    async def ensure_can_search_course(
        self,
        principal: VerifiedUserContext,
        course_id: str,
    ) -> None:
        return None

    async def filter_chunks(
        self,
        principal: VerifiedUserContext,
        course_id: str,
        chunks: tuple[DocumentChunk, ...],
    ) -> tuple[DocumentChunk, ...]:
        return chunks


class DenyAllPolicy(AllowAllPolicy):
    async def ensure_can_search_course(
        self,
        principal: VerifiedUserContext,
        course_id: str,
    ) -> None:
        raise AuthorizationError("course search denied")


class ReverseReranker:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls = 0

    async def rerank(
        self,
        query: str,
        candidates: tuple[DocumentChunk, ...],
        *,
        limit: int,
    ) -> list[RerankHit]:
        self.calls += 1
        if self.fail:
            raise RerankUnavailableError("reranker unavailable")
        return [
            RerankHit(chunk=chunk, score=float(len(candidates) - index))
            for index, chunk in enumerate(reversed(candidates))
        ][:limit]


def test_rrf_combines_channel_ranks_without_claiming_to_rerank() -> None:
    first = make_chunk("chunk-a", "二叉树", 0)
    second = make_chunk("chunk-b", "平衡树", 1)
    fused = reciprocal_rank_fusion(
        {
            "bm25": [
                ScoredChunk(chunk=first, score=8.0),
                ScoredChunk(chunk=second, score=4.0),
            ],
            "dense": [
                ScoredChunk(chunk=second, score=0.9),
                ScoredChunk(chunk=first, score=0.8),
            ],
        },
        rrf_k=60,
        weights={"bm25": 1.0, "dense": 0.5},
        limit=2,
    )

    assert [item.chunk.chunk_id for item in fused] == [
        "chunk-a",
        "chunk-b",
    ]
    assert fused[0].channel_ranks == {"bm25": 1, "dense": 2}
    assert fused[0].retrieval_score == pytest.approx(
        1.0 / 61 + 0.5 / 62
    )
    assert fused[0].rerank_score is None


def make_hybrid_service(
    chunks: tuple[DocumentChunk, ...],
    *,
    config: RetrievalConfig | None = None,
    reranker: ReverseReranker | None = None,
    policy: AllowAllPolicy | None = None,
) -> RetrievalApplicationService:
    bm25 = InMemoryBM25Index()
    dense = InMemoryVectorIndex(FakeEmbeddingGateway(dimension=64))

    async def build() -> None:
        await bm25.build(chunks)
        await dense.build(chunks)

    asyncio.run(build())
    return RetrievalApplicationService(
        index=bm25,
        dense_index=dense,
        access_policy=policy or AllowAllPolicy(),
        config=config,
        reranker=reranker,
    )


def test_service_uses_hybrid_rrf_and_returns_embedding_version() -> None:
    chunks = (
        make_chunk("chunk-tree", "二叉树子节点", 0),
        make_chunk("chunk-queue", "队列先进先出", 1),
    )
    service = make_hybrid_service(chunks)

    result = asyncio.run(
        service.search(
            "二叉树",
            course_id="course-2026",
            principal=make_principal(),
            top_k=2,
        )
    )

    assert result.strategy == "hybrid-rrf"
    assert result.embedding_model_version == "fake-embedding-v1"
    assert result.evidences
    assert result.evidences[0].retrieval_score is not None
    assert result.evidences[0].rerank_score is None


def test_enabled_reranker_changes_final_order_and_score() -> None:
    chunks = (
        make_chunk("chunk-tree", "二叉树子节点", 0),
        make_chunk("chunk-balanced", "平衡二叉树子节点", 1),
    )
    reranker = ReverseReranker()
    service = make_hybrid_service(
        chunks,
        config=RetrievalConfig(rerank_enabled=True),
        reranker=reranker,
    )

    result = asyncio.run(
        service.search(
            "二叉树",
            course_id="course-2026",
            principal=make_principal(),
            top_k=2,
        )
    )

    assert reranker.calls == 1
    assert result.strategy == "hybrid-rrf+rerank"
    assert result.evidences[0].chunk_id == "chunk-balanced"
    assert result.evidences[0].rerank_score is not None


def test_rerank_cost_tracker_records_calls_candidates_and_estimate() -> None:
    chunks = (
        make_chunk("chunk-tree", "二叉树子节点", 0),
        make_chunk("chunk-balanced", "平衡二叉树子节点", 1),
    )
    delegate = ReverseReranker()
    tracker = RerankCostTracker(
        delegate,
        cost_per_million_input_chars=2.0,
    )
    service = make_hybrid_service(
        chunks,
        config=RetrievalConfig(rerank_enabled=True),
        reranker=tracker,
    )

    result = asyncio.run(
        service.search(
            "二叉树",
            course_id="course-2026",
            principal=make_principal(),
            top_k=2,
        )
    )

    usage = tracker.usage
    assert result.evidences
    assert usage.calls == 1
    assert usage.candidate_count == 2
    assert usage.input_characters == (
        len("二叉树") + len(chunks[0].content) + len(chunks[1].content)
    )
    assert usage.estimated_cost == pytest.approx(
        usage.input_characters / 1_000_000 * 2.0
    )


def test_unavailable_reranker_degrades_with_a_warning() -> None:
    chunks = (
        make_chunk("chunk-tree", "二叉树子节点", 0),
        make_chunk("chunk-balanced", "平衡二叉树子节点", 1),
    )
    service = make_hybrid_service(
        chunks,
        config=RetrievalConfig(rerank_enabled=True),
        reranker=ReverseReranker(fail=True),
    )

    result = asyncio.run(
        service.search(
            "二叉树",
            course_id="course-2026",
            principal=make_principal(),
            top_k=2,
        )
    )

    assert result.strategy == "hybrid-rrf"
    assert "RERANK_UNAVAILABLE" in result.warnings
    assert all(evidence.rerank_score is None for evidence in result.evidences)


def test_authorization_failure_prevents_both_channels_and_rerank() -> None:
    reranker = ReverseReranker()
    service = make_hybrid_service(
        (make_chunk("chunk-tree", "二叉树", 0),),
        config=RetrievalConfig(rerank_enabled=True),
        reranker=reranker,
        policy=DenyAllPolicy(),
    )

    with pytest.raises(AuthorizationError):
        asyncio.run(
            service.search(
                "二叉树",
                course_id="course-2026",
                principal=make_principal(),
            )
        )

    assert reranker.calls == 0


def test_empty_candidate_set_does_not_claim_that_rerank_ran() -> None:
    reranker = ReverseReranker()
    service = make_hybrid_service(
        (make_chunk("chunk-tree", "二叉树", 0),),
        config=RetrievalConfig(rerank_enabled=True),
        reranker=reranker,
    )

    result = asyncio.run(
        service.search(
            "完全无关的量子场论",
            course_id="course-2026",
            principal=make_principal(),
        )
    )

    assert result.evidences == []
    assert result.strategy == "hybrid-rrf"
    assert "RERANK_UNAVAILABLE" not in result.warnings
    assert reranker.calls == 0


def test_detailed_hybrid_result_reports_both_channel_hits() -> None:
    service = make_hybrid_service(
        (
            make_chunk("chunk-tree", "二叉树子节点", 0),
            make_chunk("chunk-balanced", "平衡二叉树子节点", 1),
        )
    )

    result = asyncio.run(
        service.search_detailed(
            "二叉树",
            course_id="course-2026",
            principal=make_principal(),
            top_k=2,
        )
    )

    assert result.evidences
    evidence = result.evidences[0]
    hits = {hit.channel: hit for hit in evidence.channel_hits}
    assert set(hits) == {"bm25", "dense"}
    assert all(hit.rank >= 1 for hit in hits.values())
    assert evidence.source_reference.resource_id == "resource-hybrid"
    assert evidence.chunk_set_id == "chunkset-hybrid"
