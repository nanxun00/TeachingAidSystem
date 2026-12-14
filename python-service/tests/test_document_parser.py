"""Tests for parser selection and format-neutral document processing."""

from datetime import UTC, datetime

import pytest

from app.contracts.resources import ObjectRef, ResourceRef
from app.modules.knowledge_engine.document.parser import (
    ParsedContent,
    ParsedParagraph,
    ParserRegistry,
)
from app.modules.knowledge_engine.document.processor import (
    DocumentProcessingError,
    process_resource,
)
from app.modules.knowledge_engine.document.text_parser import (
    TextMarkdownParser,
)


CREATED_AT = datetime(2026, 12, 5, 8, 30, tzinfo=UTC)


def make_resource(
    *,
    mime_type: str = "text/markdown",
    file_name: str = "trees.md",
) -> ResourceRef:
    return ResourceRef(
        resource_id="resource-dsa",
        resource_version="03",
        course_id="course-2026",
        chapter_id="chapter-trees",
        resource_type="DOCUMENT",
        object_ref=ObjectRef(
            bucket="teaching-resources",
            object_key="course-2026/trees.md",
        ),
        file_name=file_name,
        mime_type=mime_type,
    )


class StaticJsonParser:
    parser_name = "json"
    parser_version = "1.0.0"
    supported_mime_types = frozenset({"application/json"})
    supported_extensions = frozenset({".json"})

    def parse(self, resource: ResourceRef, content: bytes) -> ParsedContent:
        return ParsedContent(
            source_text=content.decode("utf-8"),
            title="Structured lesson",
            sections=(),
            paragraphs=(
                ParsedParagraph(
                    text="JSON body",
                    paragraph_index=0,
                    section_path=(),
                ),
            ),
        )


def test_registry_selects_parser_by_normalized_mime_type() -> None:
    parser = TextMarkdownParser()
    registry = ParserRegistry(parsers=(parser,))

    selected = registry.resolve("Text/Markdown; charset=utf-8")

    assert selected is parser


def test_text_parser_exposes_its_supported_formats() -> None:
    parser = TextMarkdownParser()

    assert parser.parser_name == "text-markdown"
    assert parser.parser_version == "1.0.0"
    assert parser.supported_mime_types == frozenset(
        {"text/markdown", "text/plain", "text/x-markdown"}
    )
    assert parser.supported_extensions == frozenset({".md", ".markdown", ".txt"})


def test_generic_processor_can_use_another_registered_parser() -> None:
    registry = ParserRegistry(parsers=(StaticJsonParser(),))

    result = process_resource(
        make_resource(mime_type="application/json", file_name="lesson.json"),
        b'{"body": "ignored by this fake parser"}',
        created_at=CREATED_AT,
        registry=registry,
    )

    assert result.document.parser_name == "json"
    assert result.document.parser_version == "1.0.0"
    assert result.document.title == "Structured lesson"
    assert [chunk.content for chunk in result.chunks] == ["JSON body"]


def test_generic_processor_rejects_an_unregistered_format() -> None:
    registry = ParserRegistry(parsers=(TextMarkdownParser(),))

    with pytest.raises(DocumentProcessingError) as caught:
        process_resource(
            make_resource(mime_type="application/pdf"),
            b"%PDF-1.7",
            created_at=CREATED_AT,
            registry=registry,
        )

    assert caught.value.code == "UNSUPPORTED_MEDIA_TYPE"


def test_processor_rejects_a_mime_extension_mismatch() -> None:
    with pytest.raises(DocumentProcessingError) as caught:
        process_resource(
            make_resource(
                mime_type="text/markdown",
                file_name="lesson.pdf",
            ),
            b"# not a pdf",
            created_at=CREATED_AT,
        )

    assert caught.value.code == "MIME_EXTENSION_MISMATCH"


def test_generic_processor_preserves_text_behaviour() -> None:
    result = process_resource(
        make_resource(),
        "# 数据结构\n\n## 树\n\n树是一种非线性结构。".encode(),
        created_at=CREATED_AT,
    )

    assert result.document.parser_name == "text-markdown"
    assert result.document.title == "数据结构"
    assert result.chunks[0].section_path == ["数据结构", "树"]
    assert result.chunks[0].content == "树是一种非线性结构。"


def test_markdown_headings_do_not_require_blank_lines() -> None:
    result = process_resource(
        make_resource(),
        (
            "# 数据结构\n"
            "正文内容。\n"
            "## 树\n"
            "树是一种非线性结构。"
        ).encode(),
        created_at=CREATED_AT,
    )

    assert result.document.title == "数据结构"
    assert [
        (section["title"], section["level"])
        for section in result.document.sections
    ] == [("数据结构", 1), ("树", 2)]
    assert [chunk.section_path for chunk in result.chunks] == [
        ["数据结构"],
        ["数据结构", "树"],
    ]


def test_markdown_comments_inside_fenced_code_are_not_sections() -> None:
    result = process_resource(
        make_resource(),
        (
            "# 示例\n"
            "```python\n"
            "# 这不是标题\n"
            "```\n"
            "代码示例结束。"
        ).encode(),
        created_at=CREATED_AT,
    )

    assert [section["title"] for section in result.document.sections] == [
        "示例"
    ]
    assert result.chunks[0].content == (
        "```python\n# 这不是标题\n```\n代码示例结束。"
    )


def test_longer_fence_ignores_shorter_nested_fence() -> None:
    result = process_resource(
        make_resource(),
        (
            "# 示例\n"
            "````markdown\n"
            "```python\n"
            "# 这不是标题\n"
            "```\n"
            "````\n"
            "正文。"
        ).encode(),
        created_at=CREATED_AT,
    )

    assert [section["title"] for section in result.document.sections] == [
        "示例"
    ]


@pytest.mark.parametrize(
    ("opening_fence", "closing_fence"),
    [
        ("```text", "~~~"),
        ("```text", "``"),
        ("~~~text", "```"),
        ("~~~text", "~~"),
    ],
)
def test_non_matching_fence_does_not_close_code_block(
    opening_fence: str,
    closing_fence: str,
) -> None:
    result = process_resource(
        make_resource(),
        (
            "# 示例\n"
            f"{opening_fence}\n"
            f"{closing_fence}\n"
            "# 这不是标题\n"
            f"{opening_fence[:3]}\n"
            "正文。"
        ).encode(),
        created_at=CREATED_AT,
    )

    assert [section["title"] for section in result.document.sections] == [
        "示例"
    ]


def test_indented_fence_closes_and_resumes_heading_recognition() -> None:
    result = process_resource(
        make_resource(),
        (
            "# 外层\n"
            "   ```text\n"
            "# 这不是标题\n"
            "   ```\n"
            "# 下一章\n"
            "正文。"
        ).encode(),
        created_at=CREATED_AT,
    )

    assert [section["title"] for section in result.document.sections] == [
        "外层",
        "下一章",
    ]
    assert [chunk.section_path for chunk in result.chunks] == [
        ["外层"],
        ["下一章"],
    ]


def test_unclosed_fence_keeps_remaining_hash_lines_as_code() -> None:
    result = process_resource(
        make_resource(),
        (
            "# 外层\n"
            "~~~text\n"
            "# 这不是标题\n"
            "## 这也不是标题"
        ).encode(),
        created_at=CREATED_AT,
    )

    assert [section["title"] for section in result.document.sections] == [
        "外层"
    ]
    assert result.chunks[0].content == (
        "~~~text\n# 这不是标题\n## 这也不是标题"
    )


def test_blank_line_inside_fence_remains_in_the_same_chunk() -> None:
    result = process_resource(
        make_resource(),
        (
            "# 示例\n"
            "```text\n"
            "第一段\n"
            "\n"
            "第二段\n"
            "```"
        ).encode(),
        created_at=CREATED_AT,
    )

    assert [chunk.content for chunk in result.chunks] == [
        "```text\n第一段\n\n第二段\n```"
    ]
