"""Tests for the deterministic Retrieval BM25 baseline."""

import asyncio
from datetime import UTC, datetime

import pytest

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import (
    RetrievalEvidence as PublicRetrievalEvidence,
    RetrievalResult as PublicRetrievalResult,
    SourceLocator,
)
from app.modules.knowledge_engine.schemas import (
    DetailedRetrievalResult,
    DocumentChunk,
    RetrievalFilters,
)
from app.core.exceptions import (
    AuthorizationError,
    ConflictError,
    ValidationError,
)
from app.modules.knowledge_engine.retrieval.config import RetrievalConfig
from app.modules.knowledge_engine.retrieval.diagnostics import (
    RetrievalDiagnostics,
)
from app.modules.knowledge_engine.retrieval.index import InMemoryBM25Index
from app.modules.knowledge_engine.retrieval.service import (
    RetrievalApplicationService,
)


CREATED_AT = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)


def make_principal() -> VerifiedUserContext:
    return VerifiedUserContext(
        user_id="student-1",
        roles=("student",),
        permissions=("resource:read",),
        tenant_id="tenant-a",
        token_issuer="test-issuer",
        token_audience=("python",),
        expires_at=CREATED_AT.replace(year=2027),
        request_id="request-search",
        session_id=None,
    )


def make_chunk(
    *,
    chunk_id: str,
    content: str,
    chunk_index: int,
    page: int,
    resource_id: str = "resource-trees",
    course_id: str = "course-2026",
) -> DocumentChunk:
    return DocumentChunk(
        resource_id=resource_id,
        resource_version="03",
        chunk_id=chunk_id,
        chunk_set_id="chunkset-search",
        chunk_config_hash="config-search",
        document_id="doc-search",
        course_id=course_id,
        chapter_id="chapter-trees",
        parent_chunk_id=None,
        chunk_index=chunk_index,
        content=content,
        content_hash=f"sha256:{chunk_id}",
        section_path=["数据结构"],
        source_locator=SourceLocator(
            page_start=page,
            page_end=page,
            paragraph_index=chunk_index,
        ),
        chunker_name="text-window",
        chunker_version="1.0.0",
        metadata={"sourceBlockKind": "paragraph"},
        created_at=CREATED_AT,
    )


class ResourcePolicy:
    def __init__(
        self,
        *,
        allowed_resource_ids: set[str] | None = None,
        can_search_course: bool = True,
    ) -> None:
        self.allowed_resource_ids = allowed_resource_ids
        self.can_search_course = can_search_course

    async def ensure_can_search_course(
        self,
        principal: VerifiedUserContext,
        course_id: str,
    ) -> None:
        if not self.can_search_course:
            raise AuthorizationError("course search denied")

    async def filter_chunks(
        self,
        principal: VerifiedUserContext,
        course_id: str,
        chunks: tuple[DocumentChunk, ...],
    ) -> tuple[DocumentChunk, ...]:
        if self.allowed_resource_ids is None:
            return chunks
        return tuple(
            chunk
            for chunk in chunks
            if chunk.resource_id in self.allowed_resource_ids
        )


def make_service(
    chunks: tuple[DocumentChunk, ...],
    *,
    policy: ResourcePolicy | None = None,
    config: RetrievalConfig | None = None,
    diagnostics_sink=None,
) -> RetrievalApplicationService:
    index = InMemoryBM25Index()
    asyncio.run(index.build(chunks))
    return RetrievalApplicationService(
        index=index,
        access_policy=policy or ResourcePolicy(),
        config=config,
        diagnostics_sink=diagnostics_sink,
        trace_id_factory=lambda: "trace-search",
    )


def test_bm25_search_returns_ranked_evidence_with_source() -> None:
    service = make_service(
        (
            make_chunk(
                chunk_id="chunk-tree",
                content="二叉树每个节点最多有两个子节点。",
                chunk_index=0,
                page=3,
            ),
            make_chunk(
                chunk_id="chunk-queue",
                content="队列遵循先进先出原则。",
                chunk_index=1,
                page=5,
            ),
        )
    )

    result = asyncio.run(
        service.search(
            "二叉树的子节点",
            course_id="course-2026",
            principal=make_principal(),
        )
    )

    assert result.strategy == "bm25"
    assert result.index_version == "bm25-1.0.0:chunkset-search"
    assert result.embedding_model_version is None
    assert len(result.evidences) == 1
    evidence = result.evidences[0]
    assert evidence.chunk_id == "chunk-tree"
    assert evidence.rank == 1
    assert evidence.retrieval_trace_id == "trace-search"
    assert evidence.content == "二叉树每个节点最多有两个子节点。"
    assert evidence.resource_id == "resource-trees"
    assert evidence.resource_version == "03"
    assert evidence.source_locator.page_start == 3
    assert evidence.source_locator.paragraph_index == 0
    assert evidence.retrieval_score is not None
    assert evidence.retrieval_score > 0


def test_candidate_filter_preserves_top_k_after_authorization() -> None:
    chunks = (
        make_chunk(
            chunk_id="chunk-hidden",
            content="二叉树 子节点 二叉树 子节点",
            chunk_index=0,
            page=1,
            resource_id="resource-hidden",
        ),
        make_chunk(
            chunk_id="chunk-visible",
            content="二叉树包含子节点",
            chunk_index=1,
            page=2,
            resource_id="resource-visible",
        ),
        make_chunk(
            chunk_id="chunk-other",
            content="队列是线性结构",
            chunk_index=2,
            page=3,
            resource_id="resource-visible",
        ),
    )
    service = make_service(
        chunks,
        policy=ResourcePolicy(
            allowed_resource_ids={"resource-visible"},
        ),
        config=RetrievalConfig(default_top_k=1),
    )

    result = asyncio.run(
        service.search(
            "二叉树 子节点",
            course_id="course-2026",
            principal=make_principal(),
        )
    )

    assert [evidence.chunk_id for evidence in result.evidences] == [
        "chunk-visible"
    ]


def test_authorized_candidate_backfill_expands_past_hidden_results() -> None:
    diagnostics_reports: list[RetrievalDiagnostics] = []
    hidden_chunks = tuple(
        make_chunk(
            chunk_id=f"chunk-hidden-{index}",
            content="二叉树 子节点 " * 10,
            chunk_index=index,
            page=index + 1,
            resource_id="resource-hidden",
        )
        for index in range(6)
    )
    visible = make_chunk(
        chunk_id="chunk-visible",
        content="二叉树包含子节点",
        chunk_index=6,
        page=7,
        resource_id="resource-visible",
    )
    service = make_service(
        (*hidden_chunks, visible),
        policy=ResourcePolicy(
            allowed_resource_ids={"resource-visible"},
        ),
        config=RetrievalConfig(
            default_top_k=1,
            candidate_multiplier=1,
            max_candidate_multiplier=8,
            candidate_expansion_factor=2,
        ),
        diagnostics_sink=diagnostics_reports.append,
    )

    result = asyncio.run(
        service.search(
            "二叉树 子节点",
            course_id="course-2026",
            principal=make_principal(),
        )
    )

    assert [evidence.chunk_id for evidence in result.evidences] == [
        "chunk-visible"
    ]
    assert "CANDIDATE_RECALL_EXPANDED" in result.warnings
    assert diagnostics_reports[0].expansion_count == 3
    assert diagnostics_reports[0].final_candidate_limit == 8
    assert diagnostics_reports[0].authorized_candidate_count == 1


def test_candidate_limit_configuration_rejects_unsafe_ranges() -> None:
    with pytest.raises(
        ValueError,
        match="max_candidate_multiplier",
    ):
        RetrievalConfig(
            candidate_multiplier=4,
            max_candidate_multiplier=2,
        )
    with pytest.raises(
        ValueError,
        match="candidate_expansion_factor",
    ):
        RetrievalConfig(candidate_expansion_factor=1)


def test_search_reports_internal_diagnostics_without_public_changes() -> None:
    reports: list[RetrievalDiagnostics] = []
    service = make_service(
        (
            make_chunk(
                chunk_id="chunk-tree",
                content="二叉树包含子节点",
                chunk_index=0,
                page=1,
            ),
            make_chunk(
                chunk_id="chunk-queue",
                content="队列先进先出",
                chunk_index=1,
                page=2,
            ),
        ),
        diagnostics_sink=reports.append,
    )

    result = asyncio.run(
        service.search(
            "二叉树",
            course_id="course-2026",
            principal=make_principal(),
        )
    )

    assert result.evidences
    assert len(reports) == 1
    diagnostics = reports[0]
    assert diagnostics.trace_id == "trace-search"
    assert diagnostics.strategy == "bm25"
    assert diagnostics.requested_top_k == 10
    assert diagnostics.initial_candidate_limit == 40
    assert diagnostics.final_candidate_limit == 40
    assert diagnostics.expansion_count == 0
    assert diagnostics.raw_candidate_count == 1
    assert diagnostics.authorized_candidate_count == 1
    assert diagnostics.bm25_candidate_count == 1
    assert diagnostics.dense_candidate_count == 0
    assert diagnostics.rerank_attempted is False
    assert diagnostics.warnings == ()


def test_top_k_is_configurable_and_bounded() -> None:
    service = make_service(
        (
            make_chunk(
                chunk_id="chunk-1",
                content="树结构",
                chunk_index=0,
                page=1,
            ),
            make_chunk(
                chunk_id="chunk-2",
                content="树遍历",
                chunk_index=1,
                page=2,
            ),
        ),
        config=RetrievalConfig(
            default_top_k=1,
            min_top_k=1,
            max_top_k=2,
        ),
    )

    default_result = asyncio.run(
        service.search(
            "树",
            course_id="course-2026",
            principal=make_principal(),
        )
    )
    expanded = asyncio.run(
        service.search(
            "树",
            course_id="course-2026",
            principal=make_principal(),
            top_k=2,
        )
    )

    assert len(default_result.evidences) == 1
    assert len(expanded.evidences) == 2
    with pytest.raises(ValidationError):
        asyncio.run(
            service.search(
                "树",
                course_id="course-2026",
                principal=make_principal(),
                top_k=3,
            )
        )


@pytest.mark.parametrize("query", ["", "   "])
def test_blank_query_is_rejected(query: str) -> None:
    service = make_service(())

    with pytest.raises(ValidationError):
        asyncio.run(
            service.search(
                query,
                course_id="course-2026",
                principal=make_principal(),
            )
        )


def test_course_denial_prevents_search() -> None:
    service = make_service(
        (
            make_chunk(
                chunk_id="chunk-1",
                content="树结构",
                chunk_index=0,
                page=1,
            ),
        ),
        policy=ResourcePolicy(can_search_course=False),
    )

    with pytest.raises(AuthorizationError):
        asyncio.run(
            service.search(
                "树",
                course_id="course-2026",
                principal=make_principal(),
            )
        )


def test_index_validates_and_requires_rebuild_after_delete() -> None:
    chunks = (
        make_chunk(
            chunk_id="chunk-1",
            content="树结构",
            chunk_index=0,
            page=1,
        ),
    )

    async def scenario() -> None:
        index = InMemoryBM25Index()
        descriptor = await index.build(chunks)
        assert descriptor.chunk_count == 1
        assert await index.validate() is True
        await index.delete()
        assert await index.validate() is False
        with pytest.raises(ConflictError):
            await index.search("树", course_id="course-2026", limit=5)
        rebuilt = await index.rebuild(chunks)
        assert rebuilt.chunk_count == 1

    asyncio.run(scenario())


def test_public_search_keeps_the_stable_public_dto_shape() -> None:
    service = make_service(
        (
            make_chunk(
                chunk_id="chunk-tree",
                content="二叉树包含子节点",
                chunk_index=0,
                page=1,
            ),
        )
    )

    result = asyncio.run(
        service.search(
            "二叉树",
            course_id="course-2026",
            principal=make_principal(),
        )
    )

    assert type(result) is PublicRetrievalResult
    assert result.evidences
    evidence = result.evidences[0]
    assert type(evidence) is PublicRetrievalEvidence
    payload = result.model_dump(mode="json", by_alias=True)
    assert "channelHits" not in payload["evidences"][0]
    assert "courseId" not in payload["evidences"][0]
    assert "chunkSetId" not in payload["evidences"][0]


def test_detailed_search_adds_a_owned_provenance_and_filters() -> None:
    service = make_service(
        (
            make_chunk(
                chunk_id="chunk-tree",
                content="二叉树包含子节点",
                chunk_index=0,
                page=1,
            ),
        )
    )

    result = asyncio.run(
        service.search_detailed(
            "二叉树",
            course_id="course-2026",
            principal=make_principal(),
            filters=RetrievalFilters(
                chapter_ids=["chapter-trees"],
                chunk_set_ids=["chunkset-search"],
            ),
        )
    )

    assert isinstance(result, DetailedRetrievalResult)
    assert result.evidences
    validated = DetailedRetrievalResult.model_validate(
        result.model_dump(mode="json", by_alias=True)
    )
    assert validated == result
    evidence = result.evidences[0]
    assert evidence.course_id == "course-2026"
    assert evidence.chapter_id == "chapter-trees"
    assert evidence.chunk_set_id == "chunkset-search"
    assert evidence.section_path == ["数据结构"]
    assert evidence.source_reference.resource_id == "resource-trees"
    assert evidence.channel_hits
    assert evidence.channel_hits[0].channel == "bm25"
    assert evidence.channel_hits[0].rank == 1
    assert evidence.channel_hits[0].score is not None

    filtered = asyncio.run(
        service.search_detailed(
            "二叉树",
            course_id="course-2026",
            principal=make_principal(),
            filters=RetrievalFilters(resource_ids=[]),
        )
    )
    assert filtered.evidences == []
