"""Fixed-course Retrieval evaluation with synthetic annotated Chunk data."""

import asyncio
from datetime import UTC, datetime
import json
from pathlib import Path

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import SourceLocator
from app.modules.knowledge_engine.schemas import DocumentChunk
from app.modules.knowledge_engine.retrieval.config import RetrievalConfig
from app.modules.knowledge_engine.retrieval.embeddings import (
    FakeEmbeddingGateway,
)
from app.modules.knowledge_engine.retrieval.evaluation import (
    evaluate_retrieval,
    evaluate_retrieval_variants,
    load_evaluation_cases,
)
from app.modules.knowledge_engine.retrieval.index import (
    InMemoryBM25Index,
    tokenize,
)
from app.modules.knowledge_engine.retrieval.rerank import (
    RerankCostTracker,
    RerankHit,
)
from app.modules.knowledge_engine.retrieval.service import (
    RetrievalApplicationService,
)
from app.modules.knowledge_engine.retrieval.vector_index import (
    InMemoryVectorIndex,
)


CREATED_AT = datetime(2026, 12, 8, 14, 0, tzinfo=UTC)
FIXTURE = (
    Path(__file__).parents[1]
    / "fixtures"
    / "retrieval"
    / "evaluation_questions.json"
)


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="eval-teacher",
        roles=("teacher",),
        permissions=("resource:read",),
        tenant_id="tenant-a",
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT.replace(year=2027),
        request_id="request-evaluation",
        session_id=None,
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


class OverlapReranker:
    async def rerank(
        self,
        query: str,
        candidates: tuple[DocumentChunk, ...],
        *,
        limit: int,
    ) -> list[RerankHit]:
        query_tokens = set(tokenize(query))
        scored = [
            RerankHit(
                chunk=chunk,
                score=float(
                    len(
                        query_tokens.intersection(
                            tokenize(chunk.content)
                        )
                    )
                ),
            )
            for chunk in candidates
        ]
        scored.sort(
            key=lambda hit: (
                -hit.score,
                hit.chunk.chunk_index,
                hit.chunk.chunk_id,
            )
        )
        return scored[:limit]


def make_chunks(cases) -> tuple[DocumentChunk, ...]:
    return tuple(
        DocumentChunk(
            chunk_id=case.chunk_id,
            chunk_set_id="set-evaluation",
            chunk_config_hash="config-evaluation",
            document_id=f"doc-{case.chunk_id}",
            resource_id=case.resource_id,
            resource_version=case.resource_version,
            course_id="course-eval-2026",
            chapter_id=None,
            parent_chunk_id=None,
            chunk_index=index,
            content=case.content,
            content_hash=f"sha256:{case.chunk_id}",
            section_path=["固定评测"],
            source_locator=SourceLocator(
                page_start=case.page,
                page_end=case.page,
            ),
            chunker_name="text-window",
            chunker_version="1.0.0",
            metadata=None,
            created_at=CREATED_AT,
        )
        for index, case in enumerate(cases)
    )


def test_fixed_evaluation_set_has_at_least_fifty_labeled_questions() -> None:
    cases = load_evaluation_cases(FIXTURE)

    assert len(cases) == 50
    assert len({case.case_id for case in cases}) == 50
    assert {case.dataset_version for case in cases} == {"2026-12-08.1"}
    assert all(case.relevant_chunk_ids for case in cases)


def test_hybrid_retrieval_reports_recall_mrr_sources_and_latency() -> None:
    cases = load_evaluation_cases(FIXTURE)
    chunks = make_chunks(cases)

    async def scenario():
        bm25 = InMemoryBM25Index()
        dense = InMemoryVectorIndex(FakeEmbeddingGateway(dimension=128))
        await bm25.build(chunks)
        await dense.build(chunks)
        service = RetrievalApplicationService(
            index=bm25,
            dense_index=dense,
            access_policy=AllowAllPolicy(),
        )
        return await evaluate_retrieval(
            service,
            cases,
            principal=make_principal(),
            course_id="course-eval-2026",
            top_k=10,
        )

    report = asyncio.run(scenario())

    assert report.case_count == 50
    assert report.recall_at_k >= 0.95
    assert report.mrr_at_k >= 0.85
    assert report.citation_accuracy >= 0.95
    assert report.p50_latency_ms >= 0
    assert report.p95_latency_ms >= report.p50_latency_ms
    print(
        "RETRIEVAL_EVAL "
        f"dataset={report.dataset_version} "
        f"cases={report.case_count} top_k={report.top_k} "
        f"recall={report.recall_at_k:.4f} "
        f"mrr={report.mrr_at_k:.4f} "
        f"source_accuracy={report.citation_accuracy:.4f} "
        f"p50_ms={report.p50_latency_ms:.4f} "
        f"p95_ms={report.p95_latency_ms:.4f} "
        f"failures={len(report.failures)}"
    )


def test_evaluation_compares_bm25_hybrid_and_rerank_on_same_dataset() -> None:
    cases = load_evaluation_cases(FIXTURE)
    chunks = make_chunks(cases)

    async def scenario():
        bm25 = InMemoryBM25Index()
        dense = InMemoryVectorIndex(FakeEmbeddingGateway(dimension=128))
        await bm25.build(chunks)
        await dense.build(chunks)
        bm25_service = RetrievalApplicationService(
            index=bm25,
            access_policy=AllowAllPolicy(),
        )
        hybrid_service = RetrievalApplicationService(
            index=bm25,
            dense_index=dense,
            access_policy=AllowAllPolicy(),
        )
        rerank_tracker = RerankCostTracker(
            OverlapReranker(),
            cost_per_million_input_chars=0.5,
        )
        rerank_service = RetrievalApplicationService(
            index=bm25,
            dense_index=dense,
            access_policy=AllowAllPolicy(),
            config=RetrievalConfig(rerank_enabled=True),
            reranker=rerank_tracker,
        )
        return await evaluate_retrieval_variants(
            {
                "bm25": bm25_service,
                "hybrid": hybrid_service,
                "hybrid+rerank": rerank_service,
            },
            cases,
            principal=make_principal(),
            course_id="course-eval-2026",
            top_k=10,
            rerank_cost_trackers={
                "hybrid+rerank": rerank_tracker,
            },
        )

    comparison = asyncio.run(scenario())

    assert [variant.name for variant in comparison.variants] == [
        "bm25",
        "hybrid",
        "hybrid+rerank",
    ]
    assert all(
        variant.report.case_count == 50
        for variant in comparison.variants
    )
    rerank_variant = comparison.variants[-1]
    assert rerank_variant.rerank_usage is not None
    assert rerank_variant.rerank_usage.calls == 50
    assert rerank_variant.rerank_usage.candidate_count > 0
    assert rerank_variant.rerank_usage.input_characters > 0
    assert rerank_variant.rerank_usage.estimated_cost is not None
    for variant in comparison.variants:
        report = variant.report
        print(
            "RETRIEVAL_VARIANT "
            f"name={variant.name} "
            f"recall={report.recall_at_k:.4f} "
            f"mrr={report.mrr_at_k:.4f} "
            f"source_accuracy={report.citation_accuracy:.4f} "
            f"p50_ms={report.p50_latency_ms:.4f} "
            f"p95_ms={report.p95_latency_ms:.4f} "
            f"failures={len(report.failures)} "
            f"rerank_calls={variant.rerank_usage.calls if variant.rerank_usage else 0} "
            f"rerank_candidates={variant.rerank_usage.candidate_count if variant.rerank_usage else 0} "
            f"rerank_chars={variant.rerank_usage.input_characters if variant.rerank_usage else 0} "
            f"rerank_cost={variant.rerank_usage.estimated_cost if variant.rerank_usage else 0.0:.6f}"
        )


def test_evaluation_failure_records_question_and_retrieved_chunks() -> None:
    cases = load_evaluation_cases(FIXTURE)
    missing = cases[0]
    chunks = make_chunks(cases[1:])

    async def scenario():
        bm25 = InMemoryBM25Index()
        await bm25.build(chunks)
        service = RetrievalApplicationService(
            index=bm25,
            access_policy=AllowAllPolicy(),
        )
        return await evaluate_retrieval(
            service,
            cases,
            principal=make_principal(),
            course_id="course-eval-2026",
            top_k=10,
        )

    report = asyncio.run(scenario())
    failure = next(
        item
        for item in report.failures
        if item.case_id == missing.case_id
    )

    assert failure.question == missing.question
    assert failure.relevant_chunk_ids == missing.relevant_chunk_ids
    assert failure.recall == 0
    assert failure.reciprocal_rank == 0
    assert missing.chunk_id not in failure.retrieved_chunk_ids
    payload = report.to_dict()
    assert payload["failures"][0]["caseId"]
    json.dumps(payload, ensure_ascii=False)
