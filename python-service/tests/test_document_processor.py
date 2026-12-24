"""Tests for deterministic text-document parsing and chunking."""

from datetime import UTC, datetime

import pytest

from app.contracts.resources import ObjectRef, ResourceRef
from app.modules.knowledge_engine.document.processor import (
    ChunkingConfig,
    DocumentProcessingError,
    process_text_resource,
)


FIXED_TIME = datetime(2026, 12, 4, 8, 30, tzinfo=UTC)


def make_resource(
    *,
    version: str | int = 3,
    mime_type: str = "text/markdown",
) -> ResourceRef:
    return ResourceRef(
        resource_id="resource-dsa",
        resource_version=version,
        course_id="course-2026",
        chapter_id="chapter-trees",
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/trees.md",
        ),
        file_name="trees.md",
        mime_type=mime_type,
    )


def test_parses_headings_and_preserves_source_metadata() -> None:
    source = (
        "# 数据结构\n\n"
        "## 树\n\n"
        "树是一种非线性数据结构。\n\n"
        "二叉树每个节点最多有两个子节点。"
    ).encode()

    result = process_text_resource(
        make_resource(version="03"),
        source,
        created_at=FIXED_TIME,
    )

    assert result.document.title == "数据结构"
    assert result.document.resource_version == "03"
    assert result.document.status == "SUCCEEDED"
    assert len(result.chunks) == 2

    first, second = result.chunks
    assert first.content == "树是一种非线性数据结构。"
    assert first.section_path == ["数据结构", "树"]
    assert first.source_locator.paragraph_index == 2
    assert first.source_locator.page_start is None
    assert second.content == "二叉树每个节点最多有两个子节点。"
    assert second.chunk_index == 1
    assert second.resource_id == "resource-dsa"
    assert second.resource_version == "03"
    assert second.course_id == "course-2026"
    assert second.chapter_id == "chapter-trees"


def test_repeated_processing_produces_stable_ids() -> None:
    source = "# 图\n\n图的边可以带权值。".encode()
    resource = make_resource()

    first = process_text_resource(resource, source, created_at=FIXED_TIME)
    second = process_text_resource(resource, source, created_at=FIXED_TIME)

    assert first.document.document_id == second.document.document_id
    assert [chunk.chunk_id for chunk in first.chunks] == [
        chunk.chunk_id for chunk in second.chunks
    ]
    assert [chunk.content_hash for chunk in first.chunks] == [
        chunk.content_hash for chunk in second.chunks
    ]


def test_integer_and_string_versions_have_distinct_ids() -> None:
    source = "# 图\n\n图的边可以带权值。".encode()

    integer_version = process_text_resource(
        make_resource(version=3),
        source,
        created_at=FIXED_TIME,
    )
    string_version = process_text_resource(
        make_resource(version="3"),
        source,
        created_at=FIXED_TIME,
    )

    assert integer_version.document.resource_version == 3
    assert string_version.document.resource_version == "3"
    assert (
        integer_version.document.document_id
        != string_version.document.document_id
    )


def test_long_paragraph_is_split_with_bounded_overlap() -> None:
    sentence = "这是一个用于验证长段落切分行为的教学句子。"
    source = f"# 长文\n\n{sentence * 20}".encode()

    result = process_text_resource(
        make_resource(),
        source,
        created_at=FIXED_TIME,
        chunking=ChunkingConfig(
            max_chars=120,
            overlap_chars=20,
            min_chars=1,
        ),
    )

    assert len(result.chunks) > 1
    assert all(len(chunk.content) <= 120 for chunk in result.chunks)
    assert {chunk.source_locator.paragraph_index for chunk in result.chunks} == {1}
    assert len({chunk.chunk_id for chunk in result.chunks}) == len(result.chunks)


def test_overlap_is_exact_for_non_whitespace_source() -> None:
    result = process_text_resource(
        make_resource(),
        ("abcdefghij" * 4).encode(),
        created_at=FIXED_TIME,
        chunking=ChunkingConfig(
            max_chars=10,
            overlap_chars=3,
            min_chars=1,
        ),
    )

    assert result.chunks[1].content.startswith(result.chunks[0].content[-3:])


def test_short_tail_is_merged_and_max_chars_becomes_soft_limit() -> None:
    result = process_text_resource(
        make_resource(),
        ("甲" * 101).encode(),
        created_at=FIXED_TIME,
        chunking=ChunkingConfig(
            max_chars=100,
            overlap_chars=1,
            min_chars=50,
        ),
    )

    assert len(result.chunks) == 1
    assert len(result.chunks[0].content) == 101


def test_non_final_chunks_respect_min_chars_before_boundary_search() -> None:
    result = process_text_resource(
        make_resource(),
        ("甲" * 70 + "。" + "乙" * 140).encode(),
        created_at=FIXED_TIME,
        chunking=ChunkingConfig(
            max_chars=100,
            overlap_chars=0,
            min_chars=80,
        ),
    )

    assert len(result.chunks) > 1
    assert all(len(chunk.content) >= 80 for chunk in result.chunks[:-1])


def test_boundary_search_does_not_split_decimal_number() -> None:
    source = "AAAA3.14BBBBBBBBBB"
    result = process_text_resource(
        make_resource(),
        source.encode(),
        created_at=FIXED_TIME,
        chunking=ChunkingConfig(
            max_chars=10,
            overlap_chars=0,
            min_chars=1,
        ),
    )

    assert "3.14" in result.chunks[0].content
    assert not result.chunks[0].content.endswith("3.")


def test_boundary_search_does_not_split_abbreviation_inside_token() -> None:
    source = "AAAA e.g.ExampleWithoutSpaces"
    result = process_text_resource(
        make_resource(),
        source.encode(),
        created_at=FIXED_TIME,
        chunking=ChunkingConfig(
            max_chars=7,
            overlap_chars=0,
            min_chars=1,
        ),
    )

    assert not any(chunk.content.endswith("e.") for chunk in result.chunks)


def test_formula_without_spaces_is_split_without_content_loss() -> None:
    source = "x" * 11 + "+" + "y" * 10
    result = process_text_resource(
        make_resource(),
        source.encode(),
        created_at=FIXED_TIME,
        chunking=ChunkingConfig(
            max_chars=10,
            overlap_chars=0,
            min_chars=1,
        ),
    )

    assert "".join(chunk.content for chunk in result.chunks) == source


def test_source_shorter_than_min_chars_remains_one_chunk() -> None:
    result = process_text_resource(
        make_resource(),
        "短文".encode(),
        created_at=FIXED_TIME,
        chunking=ChunkingConfig(
            max_chars=100,
            overlap_chars=10,
            min_chars=50,
        ),
    )

    assert [chunk.content for chunk in result.chunks] == ["短文"]


def test_chunking_profile_changes_chunk_set_and_chunk_ids_only() -> None:
    source = ("甲" * 180).encode()
    resource = make_resource()

    first = process_text_resource(
        resource,
        source,
        created_at=FIXED_TIME,
        chunking=ChunkingConfig(max_chars=100, overlap_chars=10, min_chars=1),
    )
    second = process_text_resource(
        resource,
        source,
        created_at=FIXED_TIME,
        chunking=ChunkingConfig(max_chars=80, overlap_chars=5, min_chars=1),
    )

    assert first.document.document_id == second.document.document_id
    assert first.chunk_set.chunk_set_id != second.chunk_set.chunk_set_id
    assert first.chunk_set.chunk_config_hash != second.chunk_set.chunk_config_hash
    assert first.chunk_set.chunker_version == second.chunk_set.chunker_version
    assert first.chunk_set.status == "READY"
    assert second.chunk_set.status == "READY"
    assert {
        chunk.chunk_id for chunk in first.chunks
    }.isdisjoint(chunk.chunk_id for chunk in second.chunks)
    assert all(
        chunk.chunk_set_id == first.chunk_set.chunk_set_id
        and chunk.chunk_config_hash == first.chunk_set.chunk_config_hash
        for chunk in first.chunks
    )


def test_same_chunking_profile_is_deterministic() -> None:
    source = ("乙" * 180).encode()
    resource = make_resource()
    config = ChunkingConfig(max_chars=100, overlap_chars=10, min_chars=1)

    first = process_text_resource(
        resource,
        source,
        created_at=FIXED_TIME,
        chunking=config,
    )
    repeated = process_text_resource(
        resource,
        source,
        created_at=FIXED_TIME,
        chunking=config,
    )

    assert first.chunk_set == repeated.chunk_set
    assert [chunk.chunk_id for chunk in first.chunks] == [
        chunk.chunk_id for chunk in repeated.chunks
    ]


@pytest.mark.parametrize(
    ("content", "code"),
    [
        (b"", "EMPTY_DOCUMENT"),
        (b" \n\t\n", "EMPTY_DOCUMENT"),
        (b"\xff\xfe\x00", "INVALID_ENCODING"),
    ],
)
def test_invalid_documents_raise_explicit_error(content: bytes, code: str) -> None:
    with pytest.raises(DocumentProcessingError) as caught:
        process_text_resource(
            make_resource(),
            content,
            created_at=FIXED_TIME,
        )

    assert caught.value.code == code


def test_unsupported_media_type_is_rejected() -> None:
    with pytest.raises(DocumentProcessingError) as caught:
        process_text_resource(
            make_resource(mime_type="application/pdf"),
            b"%PDF-1.7",
            created_at=FIXED_TIME,
        )

    assert caught.value.code == "UNSUPPORTED_MEDIA_TYPE"
