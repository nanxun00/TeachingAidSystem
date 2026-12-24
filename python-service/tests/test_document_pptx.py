"""Tests for PPTX parsing and slide source preservation."""

from datetime import UTC, datetime
from io import BytesIO

import pytest
from pptx import Presentation

from app.contracts.resources import ObjectRef, ResourceRef
from app.modules.knowledge_engine.document.processor import (
    DocumentProcessingError,
    process_resource,
)


CREATED_AT = datetime(2026, 12, 5, 11, 0, tzinfo=UTC)
PPTX_MIME = (
    "application/vnd.openxmlformats-officedocument."
    "presentationml.presentation"
)


def make_resource(file_name: str = "trees.pptx") -> ResourceRef:
    return ResourceRef(
        resource_id="resource-dsa",
        resource_version="03",
        course_id="course-2026",
        chapter_id="chapter-trees",
        resource_type="SLIDES",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key=f"course-2026/{file_name}",
        ),
        file_name=file_name,
        mime_type=PPTX_MIME,
    )


def make_pptx() -> bytes:
    presentation = Presentation()

    first = presentation.slides.add_slide(presentation.slide_layouts[1])
    first.shapes.title.text = "数据结构"
    first.placeholders[1].text = "树是一种非线性数据结构。"

    second = presentation.slides.add_slide(presentation.slide_layouts[1])
    second.shapes.title.text = "图"
    second.placeholders[1].text = "图的边可以带权值。"

    buffer = BytesIO()
    presentation.save(buffer)
    return buffer.getvalue()


def test_pptx_parser_preserves_slide_order_and_locations() -> None:
    result = process_resource(
        make_resource(),
        make_pptx(),
        created_at=CREATED_AT,
    )

    assert result.document.parser_name == "pptx"
    assert result.document.parser_version == "1.0.0"
    assert result.document.title == "数据结构"
    assert result.document.slide_count == 2
    assert [chunk.content for chunk in result.chunks] == [
        "树是一种非线性数据结构。",
        "图的边可以带权值。",
    ]
    assert [chunk.section_path for chunk in result.chunks] == [
        ["数据结构"],
        ["图"],
    ]
    assert [
        (
            chunk.source_locator.slide_start,
            chunk.source_locator.slide_end,
        )
        for chunk in result.chunks
    ] == [(1, 1), (2, 2)]
    assert result.chunks[0].source_locator.page_start is None


def test_invalid_pptx_payload_has_a_parse_error() -> None:
    with pytest.raises(DocumentProcessingError) as caught:
        process_resource(
            make_resource(),
            b"not a pptx package",
            created_at=CREATED_AT,
        )

    assert caught.value.code == "PARSE_FAILED"


def test_pptx_tables_and_speaker_notes_are_preserved() -> None:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[5])
    slide.shapes.title.text = "树结构比较"

    table_shape = slide.shapes.add_table(
        rows=2,
        cols=2,
        left=100,
        top=100,
        width=4_000,
        height=2_000,
    )
    table = table_shape.table
    table.cell(0, 0).text = "名称"
    table.cell(0, 1).text = "说明"
    table.cell(1, 0).text = "二叉树"
    table.cell(1, 1).text = "最多两个子节点"

    slide.notes_slide.notes_text_frame.text = "提醒学生比较树的层次。"
    buffer = BytesIO()
    presentation.save(buffer)

    result = process_resource(
        make_resource(),
        buffer.getvalue(),
        created_at=CREATED_AT,
    )

    assert [chunk.content for chunk in result.chunks] == [
        "名称 | 说明",
        "二叉树 | 最多两个子节点",
        "提醒学生比较树的层次。",
    ]
    assert [
        chunk.metadata["sourceBlockKind"] for chunk in result.chunks
    ] == ["table", "table", "notes"]
    assert all(
        chunk.source_locator.slide_start == 1
        and chunk.source_locator.slide_end == 1
        for chunk in result.chunks
    )
    assert all(chunk.section_path == ["树结构比较"] for chunk in result.chunks)
    assert [
        chunk.metadata["shapeIndex"] for chunk in result.chunks[:2]
    ] == [1, 1]
    assert [
        chunk.metadata["tableRowIndex"] for chunk in result.chunks[:2]
    ] == [0, 1]


def test_pptx_paragraphs_in_one_text_frame_have_distinct_indexes() -> None:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[1])
    slide.shapes.title.text = "树的遍历"
    text_frame = slide.placeholders[1].text_frame
    text_frame.text = "先序遍历。"
    text_frame.add_paragraph().text = "后序遍历。"
    buffer = BytesIO()
    presentation.save(buffer)

    result = process_resource(
        make_resource(),
        buffer.getvalue(),
        created_at=CREATED_AT,
    )

    assert [
        chunk.source_locator.paragraph_index for chunk in result.chunks
    ] == [1, 2]
    assert [
        chunk.metadata["shapeIndex"] for chunk in result.chunks
    ] == [1, 1]
    assert [
        chunk.metadata["shapeParagraphIndex"] for chunk in result.chunks
    ] == [0, 1]


def test_notes_slide_without_text_frame_is_ignored() -> None:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[1])
    slide.shapes.title.text = "树"
    slide.placeholders[1].text = "树是一种非线性结构。"
    notes_placeholder = slide.notes_slide.notes_placeholder
    notes_placeholder._element.getparent().remove(notes_placeholder._element)
    buffer = BytesIO()
    presentation.save(buffer)

    result = process_resource(
        make_resource(),
        buffer.getvalue(),
        created_at=CREATED_AT,
    )

    assert [chunk.content for chunk in result.chunks] == [
        "树是一种非线性结构。"
    ]


def test_pptx_group_shape_text_is_preserved() -> None:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    group = slide.shapes.add_group_shape()
    text_box = group.shapes.add_textbox(0, 0, 2_000, 1_000)
    text_box.text_frame.text = "组合形状中的正文。"
    buffer = BytesIO()
    presentation.save(buffer)

    result = process_resource(
        make_resource(),
        buffer.getvalue(),
        created_at=CREATED_AT,
    )

    assert [chunk.content for chunk in result.chunks] == [
        "组合形状中的正文。"
    ]
    assert result.chunks[0].metadata["shapeIndex"] == 0


def test_pptx_group_shape_children_have_distinct_source_paths() -> None:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    group = slide.shapes.add_group_shape()
    group.shapes.add_textbox(0, 0, 2_000, 1_000).text_frame.text = "第一段。"
    group.shapes.add_textbox(0, 1_200, 2_000, 1_000).text_frame.text = "第二段。"
    buffer = BytesIO()
    presentation.save(buffer)

    result = process_resource(
        make_resource(),
        buffer.getvalue(),
        created_at=CREATED_AT,
    )

    assert [
        chunk.metadata["shapePath"] for chunk in result.chunks
    ] == [[0, 0], [0, 1]]
