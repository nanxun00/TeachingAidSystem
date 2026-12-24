"""Tests for Document idempotency, version isolation, and paging."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.contracts.resources import ObjectRef, ResourceRef
from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.modules.knowledge_engine.document.processor import (
    ChunkingConfig,
    process_text_resource,
)
from app.modules.knowledge_engine.document.repository import (
    InMemoryDocumentRepository,
)


CREATED_AT = datetime(2026, 12, 4, 8, 30, tzinfo=UTC)


def make_resource(
    *,
    version: str | int = 3,
    resource_id: str = "resource-dsa",
) -> ResourceRef:
    return ResourceRef(
        resource_id=resource_id,
        resource_version=version,
        course_id="course-2026",
        chapter_id="chapter-trees",
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/trees.md",
        ),
        file_name="trees.md",
        mime_type="text/markdown",
    )


def test_identical_ingestion_reuses_the_stored_result() -> None:
    repository = InMemoryDocumentRepository()
    resource = make_resource()
    first = process_text_resource(
        resource,
        "# 树\n\n树是一种非线性结构。".encode(),
        created_at=CREATED_AT,
    )
    repeated = process_text_resource(
        resource,
        "# 树\n\n树是一种非线性结构。".encode(),
        created_at=CREATED_AT + timedelta(minutes=5),
    )

    stored = asyncio.run(repository.save(first))
    unchanged = asyncio.run(repository.save(repeated))

    assert unchanged.document.created_at == CREATED_AT
    assert unchanged.document.document_id == stored.document.document_id
    assert [chunk.chunk_id for chunk in unchanged.chunks] == [
        chunk.chunk_id for chunk in stored.chunks
    ]


def test_same_resource_version_with_different_content_conflicts() -> None:
    repository = InMemoryDocumentRepository()
    resource = make_resource(version="03")
    first = process_text_resource(
        resource,
        "# 树\n\n第一版正文。".encode(),
        created_at=CREATED_AT,
    )
    conflicting = process_text_resource(
        resource,
        "# 树\n\n版本号相同但正文不同。".encode(),
        created_at=CREATED_AT,
    )

    asyncio.run(repository.save(first))

    with pytest.raises(ConflictError):
        asyncio.run(repository.save(conflicting))


def test_resource_versions_are_isolated_and_pages_are_ordered() -> None:
    repository = InMemoryDocumentRepository()
    old_resource = make_resource(version="03")
    new_resource = make_resource(version="04")
    source = (
        b"# 2026\n\nFirst paragraph.\n\n"
        b"# 2027\n\nSecond paragraph.\n\n"
        b"# 2028\n\nThird paragraph."
    )
    old = process_text_resource(old_resource, source, created_at=CREATED_AT)
    new = process_text_resource(new_resource, source, created_at=CREATED_AT)

    assert old.document.document_id != new.document.document_id

    asyncio.run(repository.save(old))
    asyncio.run(repository.save(new))
    asyncio.run(
        repository.activate_chunk_set(
            old.document.document_id,
            old.chunk_set.chunk_set_id,
        )
    )

    old_document = asyncio.run(repository.get_document(old.document.document_id))
    new_document = asyncio.run(repository.get_document(new.document.document_id))
    assert old_document.resource_version == "03"
    assert new_document.resource_version == "04"

    first_page = asyncio.run(
        repository.list_chunks(old.document.document_id, page=1, page_size=2)
    )
    second_page = asyncio.run(
        repository.list_chunks(old.document.document_id, page=2, page_size=2)
    )
    assert [chunk.chunk_index for chunk in first_page.items] == [0, 1]
    assert first_page.has_next is True
    assert [chunk.chunk_index for chunk in second_page.items] == [2]
    assert second_page.has_next is False
    assert first_page.total == 3


def test_missing_document_raises_resource_not_found() -> None:
    repository = InMemoryDocumentRepository()

    with pytest.raises(ResourceNotFoundError):
        asyncio.run(repository.get_document("doc-missing"))

    with pytest.raises(ResourceNotFoundError):
        asyncio.run(repository.list_chunks("doc-missing", page=1, page_size=10))


def test_chunk_sets_coexist_with_one_active_and_support_rollback() -> None:
    repository = InMemoryDocumentRepository()
    resource = make_resource()
    source = ("丙" * 180).encode()
    first = process_text_resource(
        resource,
        source,
        created_at=CREATED_AT,
        chunking=ChunkingConfig(max_chars=100, overlap_chars=10),
    )
    second = process_text_resource(
        resource,
        source,
        created_at=CREATED_AT + timedelta(minutes=1),
        chunking=ChunkingConfig(max_chars=80, overlap_chars=5),
    )

    saved_first = asyncio.run(repository.save(first))
    saved_second = asyncio.run(repository.save(second))

    assert saved_first.chunk_set.status == "READY"
    assert saved_first.chunk_set.activated_at is None
    assert saved_second.chunk_set.status == "READY"
    assert saved_second.chunk_set.activated_at is None

    sets = asyncio.run(
        repository.list_chunk_sets(first.document.document_id)
    )
    assert {
        chunk_set.chunk_set_id: chunk_set.status for chunk_set in sets
    } == {
        first.chunk_set.chunk_set_id: "READY",
        second.chunk_set.chunk_set_id: "READY",
    }

    with pytest.raises(ResourceNotFoundError):
        asyncio.run(
            repository.list_chunks(
                first.document.document_id,
                page=1,
                page_size=10,
            )
        )

    first_set_chunks = asyncio.run(
        repository.list_chunks(
            first.document.document_id,
            page=1,
            page_size=10,
            chunk_set_id=first.chunk_set.chunk_set_id,
        )
    )
    assert {
        chunk.chunk_set_id for chunk in first_set_chunks.items
    } == {first.chunk_set.chunk_set_id}

    activated_first = asyncio.run(
        repository.activate_chunk_set(
            first.document.document_id,
            first.chunk_set.chunk_set_id,
        )
    )
    assert activated_first.status == "ACTIVE"

    activated = asyncio.run(
        repository.activate_chunk_set(
            first.document.document_id,
            second.chunk_set.chunk_set_id,
        )
    )
    assert activated.status == "ACTIVE"
    sets = asyncio.run(
        repository.list_chunk_sets(first.document.document_id)
    )
    assert {
        chunk_set.chunk_set_id: chunk_set.status for chunk_set in sets
    } == {
        first.chunk_set.chunk_set_id: "SUPERSEDED",
        second.chunk_set.chunk_set_id: "ACTIVE",
    }
    active_chunks = asyncio.run(
        repository.list_chunks(
            first.document.document_id,
            page=1,
            page_size=10,
        )
    )
    assert {
        chunk.chunk_set_id for chunk in active_chunks.items
    } == {second.chunk_set.chunk_set_id}

    rolled_back = asyncio.run(
        repository.rollback_chunk_set(
            first.document.document_id,
            first.chunk_set.chunk_set_id,
        )
    )
    assert rolled_back.status == "ACTIVE"
    active_chunks = asyncio.run(
        repository.list_chunks(
            first.document.document_id,
            page=1,
            page_size=10,
        )
    )
    assert {
        chunk.chunk_set_id for chunk in active_chunks.items
    } == {first.chunk_set.chunk_set_id}


def test_repeating_a_chunk_set_does_not_create_another_version() -> None:
    repository = InMemoryDocumentRepository()
    resource = make_resource()
    config = ChunkingConfig(max_chars=100, overlap_chars=10)
    first = process_text_resource(
        resource,
        ("丁" * 180).encode(),
        created_at=CREATED_AT,
        chunking=config,
    )
    repeated = process_text_resource(
        resource,
        ("丁" * 180).encode(),
        created_at=CREATED_AT + timedelta(minutes=2),
        chunking=config,
    )

    asyncio.run(repository.save(first))
    asyncio.run(repository.save(repeated))

    sets = asyncio.run(
        repository.list_chunk_sets(first.document.document_id)
    )
    assert [chunk_set.chunk_set_id for chunk_set in sets] == [
        first.chunk_set.chunk_set_id
    ]


def test_superseded_resource_version_stops_document_queries() -> None:
    repository = InMemoryDocumentRepository()
    old = process_text_resource(
        make_resource(version="03"),
        "# 版本\n\n旧版本正文。".encode(),
        created_at=CREATED_AT,
    )
    new = process_text_resource(
        make_resource(version="04"),
        "# 版本\n\n新版本正文。".encode(),
        created_at=CREATED_AT,
    )
    asyncio.run(repository.save(old))
    asyncio.run(repository.save(new))
    asyncio.run(
        repository.activate_chunk_set(
            old.document.document_id,
            old.chunk_set.chunk_set_id,
        )
    )

    asyncio.run(
        repository.set_resource_version_status(
            tenant_id="default",
            resource_id="resource-dsa",
            resource_version="03",
            status="SUPERSEDED",
        )
    )

    with pytest.raises(ResourceNotFoundError):
        asyncio.run(repository.get_document(old.document.document_id))
    with pytest.raises(ResourceNotFoundError):
        asyncio.run(
            repository.list_chunks(
                old.document.document_id,
                page=1,
                page_size=10,
            )
        )
    assert asyncio.run(
        repository.get_document(new.document.document_id)
    ).resource_version == "04"


def test_activating_new_resource_version_supersedes_old_version() -> None:
    repository = InMemoryDocumentRepository()
    old = process_text_resource(
        make_resource(version="03"),
        "# 版本\n\n旧版本正文。".encode(),
        created_at=CREATED_AT,
    )
    new = process_text_resource(
        make_resource(version="04"),
        "# 版本\n\n新版本正文。".encode(),
        created_at=CREATED_AT + timedelta(minutes=1),
    )
    asyncio.run(repository.save(old))
    asyncio.run(repository.save(new))

    asyncio.run(
        repository.set_resource_version_status(
            tenant_id="default",
            resource_id="resource-dsa",
            resource_version="04",
            status="ACTIVE",
        )
    )

    with pytest.raises(ResourceNotFoundError):
        asyncio.run(repository.get_document(old.document.document_id))
    assert asyncio.run(
        repository.get_document(new.document.document_id)
    ).resource_version == "04"
