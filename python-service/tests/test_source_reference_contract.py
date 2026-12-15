"""Tests for the task-book-required SourceReference contract."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.contracts.resources import (
    ObjectRef,
    ResourceRef,
    SourceLocator,
)
from app.modules.knowledge_engine.document.processor import (
    process_text_resource,
)
from app.modules.knowledge_engine.schemas import (
    DocumentChunk,
    RetrievalEvidence,
    SourceReference,
)


CREATED_AT = datetime(2026, 12, 8, 21, 0, tzinfo=UTC)


def make_resource() -> ResourceRef:
    return ResourceRef(
        resource_id="resource-source",
        resource_version="03",
        course_id="course-2026",
        chapter_id="chapter-trees",
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/source.md",
        ),
        file_name="source.md",
        mime_type="text/markdown",
    )


def make_chunk() -> DocumentChunk:
    return process_text_resource(
        make_resource(),
        "# 树\n\n树是一种非线性结构。".encode(),
        created_at=CREATED_AT,
    ).chunks[0]


def test_document_chunk_exposes_consistent_source_reference() -> None:
    chunk = make_chunk()

    assert isinstance(chunk.source_reference, SourceReference)
    assert chunk.source_reference.resource_id == chunk.resource_id
    assert (
        chunk.source_reference.resource_version
        == chunk.resource_version
    )
    assert chunk.source_reference.course_id == chunk.course_id
    assert chunk.source_reference.chapter_id == chunk.chapter_id
    assert (
        chunk.source_reference.source_locator
        == chunk.source_locator
    )
    payload = chunk.model_dump(mode="json", by_alias=True)
    assert payload["sourceReference"]["resourceId"] == "resource-source"
    assert (
        payload["sourceReference"]["sourceLocator"]["paragraphIndex"]
        == chunk.source_locator.paragraph_index
    )


def test_retrieval_evidence_exposes_source_reference() -> None:
    evidence = RetrievalEvidence(
        resource_id="resource-source",
        resource_version="03",
        course_id="course-2026",
        chapter_id="chapter-trees",
        chunk_id="chunk-source",
        content="树是一种非线性结构。",
        source_locator=SourceLocator(paragraph_index=1),
        evidence_id="evidence-1",
        retrieval_score=1.0,
        rerank_score=None,
        rank=1,
        retrieval_trace_id="trace-1",
        chunk_set_id="chunkset-source",
    )

    assert evidence.source_reference.resource_id == "resource-source"
    assert evidence.source_reference.course_id == "course-2026"
    assert evidence.source_reference.chapter_id == "chapter-trees"
    assert retrieval_payload(evidence)["sourceReference"][
        "resourceVersion"
    ] == "03"
    validated = RetrievalEvidence.model_validate(
        retrieval_payload(evidence)
    )
    assert validated == evidence


def test_inconsistent_source_reference_is_rejected() -> None:
    chunk = make_chunk()
    payload = chunk.model_dump(mode="python")
    payload["sourceReference"] = SourceReference(
        resource_id="different-resource",
        resource_version=chunk.resource_version,
        course_id=chunk.course_id,
        chapter_id=chunk.chapter_id,
        source_locator=chunk.source_locator,
    )

    with pytest.raises(
        ValidationError,
        match="source reference does not match",
    ):
        DocumentChunk.model_validate(payload)


def retrieval_payload(evidence: RetrievalEvidence) -> dict[str, object]:
    return evidence.model_dump(mode="json", by_alias=True)
