"""UTF-8 text and Markdown parser."""

from __future__ import annotations

import re
from pathlib import Path

from app.contracts.resources import ResourceRef
from app.modules.knowledge_engine.document.errors import (
    DocumentProcessingError,
)
from app.modules.knowledge_engine.document.markdown import (
    FenceState,
    fence_transition,
)
from app.modules.knowledge_engine.document.parser import (
    ParsedContent,
    ParsedParagraph,
)

HEADING_PATTERN = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")


class TextMarkdownParser:
    """Parses UTF-8 plain text and Markdown headings."""

    parser_name = "text-markdown"
    parser_version = "1.0.0"
    supported_mime_types = frozenset(
        {"text/markdown", "text/plain", "text/x-markdown"}
    )
    supported_extensions = frozenset({".md", ".markdown", ".txt"})

    def parse(self, resource: ResourceRef, content: bytes) -> ParsedContent:
        text = _decode_utf8(content)
        headings: list[tuple[int, str]] = []
        paragraphs: list[ParsedParagraph] = []
        sections: list[dict[str, str | int]] = []
        title: str | None = None
        pending_lines: list[str] = []
        block_index = 0
        fence: FenceState | None = None

        def flush_paragraph() -> None:
            nonlocal block_index

            block = "\n".join(pending_lines).strip()
            pending_lines.clear()
            if not block:
                return
            paragraphs.append(
                ParsedParagraph(
                    text=block,
                    paragraph_index=block_index,
                    section_path=tuple(
                        heading_text for _, heading_text in headings
                    ),
                )
            )
            block_index += 1

        for raw_line in text.splitlines():
            line = raw_line.rstrip()
            if not line.strip():
                if fence is not None:
                    pending_lines.append(line)
                else:
                    flush_paragraph()
                continue

            indentation = len(line) - len(line.lstrip(" "))
            heading = None
            if fence is None and indentation <= 3:
                heading = HEADING_PATTERN.fullmatch(line.lstrip(" "))

            if heading is not None:
                flush_paragraph()
                level = len(heading.group(1))
                heading_text = heading.group(2).strip()
                while headings and headings[-1][0] >= level:
                    headings.pop()
                headings.append((level, heading_text))
                if level == 1 and title is None:
                    title = heading_text
                sections.append(
                    {
                        "title": heading_text,
                        "level": level,
                        "paragraphIndex": block_index,
                    }
                )
                block_index += 1
                continue

            pending_lines.append(line)
            fence = fence_transition(line, fence)

        flush_paragraph()

        fallback_title = Path(resource.file_name).stem or resource.file_name
        if title is None and headings:
            title = headings[0][1]

        return ParsedContent(
            source_text=text.strip(),
            title=title or fallback_title,
            sections=tuple(sections),
            paragraphs=tuple(paragraphs),
        )


def _decode_utf8(content: bytes) -> str:
    if not content or not content.strip():
        raise DocumentProcessingError("EMPTY_DOCUMENT", "document is empty")

    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DocumentProcessingError(
            "INVALID_ENCODING",
            "document must be valid UTF-8 text",
        ) from exc

    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.strip():
        raise DocumentProcessingError("EMPTY_DOCUMENT", "document is empty")
    return normalized
