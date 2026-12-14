"""Tests for conservative text cleaning before chunking."""

from datetime import UTC, datetime

from app.contracts.resources import ObjectRef, ResourceRef
from app.modules.knowledge_engine.document.cleaning import (
    CleaningConfig,
    clean_parsed_content_with_report,
)
from app.modules.knowledge_engine.document.parser import (
    ParsedContent,
    ParsedParagraph,
)
from app.modules.knowledge_engine.document.processor import process_resource


CREATED_AT = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


def make_resource() -> ResourceRef:
    return ResourceRef(
        resource_id="resource-clean",
        resource_version=3,
        course_id="course-2026",
        chapter_id=None,
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/cleaning.md",
        ),
        file_name="cleaning.md",
        mime_type="text/markdown",
    )


def test_cleaning_removes_controls_and_collapses_regular_whitespace() -> None:
    result = process_resource(
        make_resource(),
        "# 标题\n\n树\x00结构     示例。".encode(),
        created_at=CREATED_AT,
    )

    assert result.chunks[0].content == "树结构 示例。"


def test_cleaning_preserves_fenced_code_whitespace_and_hashes() -> None:
    result = process_resource(
        make_resource(),
        (
            "# 示例\n"
            "```text\n"
            "value  with   spaces\n"
            "# keep this\n"
            "```"
        ).encode(),
        created_at=CREATED_AT,
    )

    assert result.chunks[0].content == (
        "```text\nvalue  with   spaces\n# keep this\n```"
    )


def test_cleaning_does_not_rewrite_numbers_or_negation() -> None:
    result = process_resource(
        make_resource(),
        "# 示例\n\n原始价格 3.14，不是 4.0。".encode(),
        created_at=CREATED_AT,
    )

    assert result.chunks[0].content == "原始价格 3.14，不是 4.0。"


def test_cleaning_preserves_exact_duplicate_paragraphs() -> None:
    result = process_resource(
        make_resource(),
        "# 示例\n\n重复内容。\n\n重复内容。".encode(),
        created_at=CREATED_AT,
    )

    assert [chunk.content for chunk in result.chunks] == [
        "重复内容。",
        "重复内容。",
    ]


def test_cleaning_normalizes_nbsp_and_zero_width_space() -> None:
    result = process_resource(
        make_resource(),
        "# 示例\n\n树\u00a0结构\u200b示例。".encode(),
        created_at=CREATED_AT,
    )

    assert result.chunks[0].content == "树 结构示例。"


def test_cleaning_preserves_markdown_list_indentation() -> None:
    result = process_resource(
        make_resource(),
        "# 示例\n- 父级\n    - 子级".encode(),
        created_at=CREATED_AT,
    )

    assert result.chunks[0].content == "- 父级\n    - 子级"


def make_parsed(
    paragraphs: tuple[ParsedParagraph, ...],
    *,
    page_count: int | None = None,
) -> ParsedContent:
    return ParsedContent(
        source_text="\n\n".join(paragraph.text for paragraph in paragraphs),
        title="cleaning",
        sections=(),
        paragraphs=paragraphs,
        page_count=page_count,
    )


def test_cleaning_removes_same_page_exact_duplicate_with_overlapping_bbox() -> None:
    parsed = make_parsed(
        (
            ParsedParagraph(
                text="重复内容。",
                paragraph_index=0,
                section_path=(),
                page_index=1,
                source_metadata=(
                    ("mineruBoundingBox", [0.10, 0.10, 0.50, 0.20]),
                ),
            ),
            ParsedParagraph(
                text="重复内容。",
                paragraph_index=1,
                section_path=(),
                page_index=1,
                source_metadata=(
                    ("mineruBoundingBox", [0.11, 0.105, 0.49, 0.195]),
                ),
            ),
        ),
        page_count=1,
    )

    cleaned = clean_parsed_content_with_report(
        parsed,
        CleaningConfig(remove_repeated_headers_footers=False),
    )

    assert [paragraph.text for paragraph in cleaned.content.paragraphs] == [
        "重复内容。"
    ]
    assert cleaned.content.paragraphs[0].paragraph_index == 0
    assert len(cleaned.report.removed) == 1
    assert cleaned.report.removed[0].rule_id == (
        "same_page_overlapping_duplicate"
    )
    assert cleaned.report.removed[0].paragraph_index == 1


def test_cleaning_preserves_cross_page_exact_duplicates() -> None:
    parsed = make_parsed(
        tuple(
            ParsedParagraph(
                text="跨页重复内容。",
                paragraph_index=index,
                section_path=(),
                page_index=index + 1,
                source_metadata=(
                    ("mineruBoundingBox", [0.10, 0.10, 0.50, 0.20]),
                ),
            )
            for index in range(3)
        ),
        page_count=3,
    )

    cleaned = clean_parsed_content_with_report(
        parsed,
        CleaningConfig(remove_repeated_headers_footers=False),
    )

    assert [paragraph.text for paragraph in cleaned.content.paragraphs] == [
        "跨页重复内容。",
        "跨页重复内容。",
        "跨页重复内容。",
    ]
    assert cleaned.report.removed == ()


def test_cleaning_preserves_same_page_duplicate_without_position_overlap() -> None:
    parsed = make_parsed(
        (
            ParsedParagraph(
                text="位置不同的内容。",
                paragraph_index=0,
                section_path=(),
                page_index=1,
                source_metadata=(
                    ("mineruBoundingBox", [0.10, 0.10, 0.30, 0.20]),
                ),
            ),
            ParsedParagraph(
                text="位置不同的内容。",
                paragraph_index=1,
                section_path=(),
                page_index=1,
                source_metadata=(
                    ("mineruBoundingBox", [0.60, 0.60, 0.90, 0.80]),
                ),
            ),
        ),
        page_count=1,
    )

    cleaned = clean_parsed_content_with_report(
        parsed,
        CleaningConfig(remove_repeated_headers_footers=False),
    )

    assert len(cleaned.content.paragraphs) == 2
    assert cleaned.report.removed == ()


def test_cleaning_preserves_near_duplicate_text_with_overlapping_bbox() -> None:
    parsed = make_parsed(
        (
            ParsedParagraph(
                text="这是教学定义。",
                paragraph_index=0,
                section_path=(),
                page_index=1,
                source_metadata=(
                    ("mineruBoundingBox", [0.10, 0.10, 0.50, 0.20]),
                ),
            ),
            ParsedParagraph(
                text="这是教学定义！",
                paragraph_index=1,
                section_path=(),
                page_index=1,
                source_metadata=(
                    ("mineruBoundingBox", [0.10, 0.10, 0.50, 0.20]),
                ),
            ),
        ),
        page_count=1,
    )

    cleaned = clean_parsed_content_with_report(
        parsed,
        CleaningConfig(remove_repeated_headers_footers=False),
    )

    assert [paragraph.text for paragraph in cleaned.content.paragraphs] == [
        "这是教学定义。",
        "这是教学定义！",
    ]
    assert cleaned.report.removed == ()


def test_cleaning_removes_header_repeated_on_sixty_percent_and_three_pages() -> None:
    paragraphs: list[ParsedParagraph] = []
    paragraph_index = 0
    for page_index in range(1, 6):
        if page_index <= 3:
            paragraphs.append(
                ParsedParagraph(
                    text="数据结构课程讲义",
                    paragraph_index=paragraph_index,
                    section_path=(),
                    page_index=page_index,
                )
            )
            paragraph_index += 1
        paragraphs.append(
            ParsedParagraph(
                text=f"第 {page_index} 页正文。",
                paragraph_index=paragraph_index,
                section_path=(),
                page_index=page_index,
            )
        )
        paragraph_index += 1
    parsed = make_parsed(tuple(paragraphs), page_count=5)

    cleaned = clean_parsed_content_with_report(parsed)

    assert [paragraph.text for paragraph in cleaned.content.paragraphs] == [
        "第 1 页正文。",
        "第 2 页正文。",
        "第 3 页正文。",
        "第 4 页正文。",
        "第 5 页正文。",
    ]
    assert len(cleaned.report.removed) == 3
    assert {
        action.rule_id for action in cleaned.report.removed
    } == {"repeated_header_footer"}


def test_cleaning_preserves_header_repeated_on_only_two_pages() -> None:
    parsed = make_parsed(
        (
            ParsedParagraph(
                text="课程讲义",
                paragraph_index=0,
                section_path=(),
                page_index=1,
            ),
            ParsedParagraph(
                text="第一页正文。",
                paragraph_index=1,
                section_path=(),
                page_index=1,
            ),
            ParsedParagraph(
                text="课程讲义",
                paragraph_index=2,
                section_path=(),
                page_index=2,
            ),
            ParsedParagraph(
                text="第二页正文。",
                paragraph_index=3,
                section_path=(),
                page_index=2,
            ),
            ParsedParagraph(
                text="第三页正文。",
                paragraph_index=4,
                section_path=(),
                page_index=3,
            ),
        ),
        page_count=3,
    )

    cleaned = clean_parsed_content_with_report(parsed)

    assert [paragraph.text for paragraph in cleaned.content.paragraphs].count(
        "课程讲义"
    ) == 2
    assert cleaned.report.removed == ()


def test_cleaning_removes_explicit_page_numbers_and_keeps_audit_location() -> None:
    parsed = make_parsed(
        tuple(
            ParsedParagraph(
                text=str(page_index),
                paragraph_index=page_index - 1,
                section_path=(),
                page_index=page_index,
                source_metadata=(("mineruBlockType", "page_number"),),
            )
            for page_index in range(1, 4)
        ),
        page_count=3,
    )

    cleaned = clean_parsed_content_with_report(
        parsed,
        CleaningConfig(remove_repeated_headers_footers=False),
    )

    assert cleaned.content.paragraphs == ()
    assert [
        (action.rule_id, action.page_index, action.text)
        for action in cleaned.report.removed
    ] == [
        ("page_number", 1, "1"),
        ("page_number", 2, "2"),
        ("page_number", 3, "3"),
    ]


def test_cleaning_preserves_garbled_text_and_marks_manual_review() -> None:
    parsed = make_parsed(
        (
            ParsedParagraph(
                text="无法识别\ufffd内容。",
                paragraph_index=0,
                section_path=(),
                page_index=1,
            ),
        ),
        page_count=1,
    )

    cleaned = clean_parsed_content_with_report(parsed)

    assert cleaned.content.paragraphs[0].text == "无法识别\ufffd内容。"
    assert dict(cleaned.content.paragraphs[0].source_metadata) == {
        "cleaningIssue": "garbled_text_after_ocr",
        "cleaningReviewRequired": True,
    }
    assert len(cleaned.report.review_required) == 1
    assert cleaned.report.review_required[0].rule_id == "garbled_text"


def test_cleaning_marks_garbled_titles_and_sections_for_manual_review() -> None:
    parsed = ParsedContent(
        source_text="坏\ufffd标题\n\n章节\ufffd",
        title="坏\ufffd标题",
        sections=({"title": "章节\ufffd", "paragraphIndex": 0},),
        paragraphs=(
            ParsedParagraph(
                text="正常正文。",
                paragraph_index=1,
                section_path=("章节\ufffd",),
                page_index=1,
            ),
        ),
        page_count=1,
    )

    cleaned = clean_parsed_content_with_report(parsed)

    assert {
        action.text for action in cleaned.report.review_required
    } == {"坏\ufffd标题", "章节\ufffd"}
    assert {
        action.rule_id for action in cleaned.report.review_required
    } == {"garbled_text"}
