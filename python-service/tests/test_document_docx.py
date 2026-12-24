"""Tests for DOCX parsing and Word structure preservation."""

from datetime import UTC, datetime
from io import BytesIO

import pytest
from docx import Document

from app.contracts.resources import ObjectRef, ResourceRef
from app.modules.knowledge_engine.document.processor import (
    DocumentProcessingError,
    process_resource,
)


CREATED_AT = datetime(2026, 12, 5, 10, 30, tzinfo=UTC)
DOCX_MIME = (
    "application/vnd.openxmlformats-officedocument."
    "wordprocessingml.document"
)


def make_resource(file_name: str = "trees.docx") -> ResourceRef:
    return ResourceRef(
        resource_id="resource-dsa",
        resource_version="03",
        course_id="course-2026",
        chapter_id="chapter-trees",
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key=f"course-2026/{file_name}",
        ),
        file_name=file_name,
        mime_type=DOCX_MIME,
    )


def make_docx() -> bytes:
    document = Document()
    document.add_heading("数据结构", level=1)
    document.add_heading("树", level=2)
    document.add_paragraph("树是一种非线性数据结构。")
    document.add_heading("二叉树", level=3)
    document.add_paragraph("二叉树每个节点最多有两个子节点。")
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_docx_parser_preserves_heading_hierarchy_and_positions() -> None:
    result = process_resource(
        make_resource(),
        make_docx(),
        created_at=CREATED_AT,
    )

    assert result.document.parser_name == "docx"
    assert result.document.parser_version == "1.0.0"
    assert result.document.title == "数据结构"
    assert [chunk.content for chunk in result.chunks] == [
        "树是一种非线性数据结构。",
        "二叉树每个节点最多有两个子节点。",
    ]
    assert [chunk.section_path for chunk in result.chunks] == [
        ["数据结构", "树"],
        ["数据结构", "树", "二叉树"],
    ]
    assert [
        chunk.source_locator.paragraph_index for chunk in result.chunks
    ] == [2, 4]
    assert result.chunks[0].source_locator.page_start is None


def test_docx_tables_are_preserved_in_document_order() -> None:
    document = Document()
    document.add_heading("数据结构", level=1)
    document.add_paragraph("下表比较树结构。")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "名称"
    table.cell(0, 1).text = "说明"
    table.cell(1, 0).text = "二叉树"
    table.cell(1, 1).text = "最多两个子节点"
    document.add_paragraph("表格之后的正文。")
    buffer = BytesIO()
    document.save(buffer)

    result = process_resource(
        make_resource(),
        buffer.getvalue(),
        created_at=CREATED_AT,
    )

    assert [chunk.content for chunk in result.chunks] == [
        "下表比较树结构。",
        "名称 | 说明",
        "二叉树 | 最多两个子节点",
        "表格之后的正文。",
    ]
    assert [
        chunk.metadata["sourceBlockKind"] for chunk in result.chunks
    ] == ["paragraph", "table", "table", "paragraph"]
    assert result.chunks[1].section_path == ["数据结构"]
    assert [
        chunk.source_locator.paragraph_index for chunk in result.chunks
    ] == [1, 2, 3, 4]
    assert [
        chunk.metadata["tableRowIndex"] for chunk in result.chunks[1:3]
    ] == [0, 1]
    assert all(
        chunk.metadata["tableIndex"] == 0
        for chunk in result.chunks[1:3]
    )


def test_docx_merged_table_cell_text_is_emitted_once() -> None:
    document = Document()
    document.add_heading("数据结构", level=1)
    table = document.add_table(rows=1, cols=2)
    merged = table.cell(0, 0).merge(table.cell(0, 1))
    merged.text = "合并单元格"
    document.add_paragraph("表格后的正文。")
    buffer = BytesIO()
    document.save(buffer)

    result = process_resource(
        make_resource(),
        buffer.getvalue(),
        created_at=CREATED_AT,
    )

    assert [chunk.content for chunk in result.chunks] == [
        "合并单元格",
        "表格后的正文。",
    ]


def test_docx_without_body_text_is_rejected() -> None:
    document = Document()
    document.add_heading("只有标题", level=1)
    buffer = BytesIO()
    document.save(buffer)

    with pytest.raises(DocumentProcessingError) as caught:
        process_resource(
            make_resource(),
            buffer.getvalue(),
            created_at=CREATED_AT,
        )

    assert caught.value.code == "EMPTY_DOCUMENT"


def test_invalid_docx_payload_has_a_parse_error() -> None:
    with pytest.raises(DocumentProcessingError) as caught:
        process_resource(
            make_resource(),
            b"not a docx package",
            created_at=CREATED_AT,
        )

    assert caught.value.code == "PARSE_FAILED"


def test_legacy_doc_is_not_misrepresented_as_docx() -> None:
    resource = make_resource("legacy.doc").model_copy(
        update={"mime_type": "application/msword"}
    )

    with pytest.raises(DocumentProcessingError) as caught:
        process_resource(
            resource,
            b"old word content",
            created_at=CREATED_AT,
        )

    assert caught.value.code == "LEGACY_FORMAT_REQUIRES_CONVERSION"
