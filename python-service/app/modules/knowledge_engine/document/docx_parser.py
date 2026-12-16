"""DOCX parser backed by python-docx."""

from __future__ import annotations

import re
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from docx.table import Table, _Row
from docx.text.paragraph import Paragraph

from app.contracts.resources import ResourceRef
from app.modules.knowledge_engine.document.errors import (
    DocumentProcessingError,
)
from app.modules.knowledge_engine.document.parser import (
    ParsedContent,
    ParsedParagraph,
)

DOCX_MIME_TYPE = (
    "application/vnd.openxmlformats-officedocument."
    "wordprocessingml.document"
)
HEADING_STYLE_PATTERN = re.compile(
    r"^(?:Heading|标题)[ \t]*([1-6])$",
    re.IGNORECASE,
)


class DocxParser:
    """Extracts section hierarchy and paragraphs from DOCX files."""

    parser_name = "docx"
    parser_version = "1.0.0"
    supported_mime_types = frozenset({DOCX_MIME_TYPE})
    supported_extensions = frozenset({".docx"})

    def parse(self, resource: ResourceRef, content: bytes) -> ParsedContent:
        try:
            document = Document(BytesIO(content))
        except (
            BadZipFile,
            KeyError,
            PackageNotFoundError,
            ValueError,
        ) as exc:
            raise DocumentProcessingError(
                "PARSE_FAILED",
                "document is not a valid DOCX package",
            ) from exc

        headings: list[tuple[int, str]] = []
        paragraphs: list[ParsedParagraph] = []
        sections: list[dict[str, str | int]] = []
        source_parts: list[str] = []
        title: str | None = None
        paragraph_index = 0
        table_index = 0

        for block in document.iter_inner_content():
            if isinstance(block, Paragraph):
                text = block.text.strip()
                if not text:
                    paragraph_index += 1
                    continue

                source_parts.append(text)
                heading_match = HEADING_STYLE_PATTERN.fullmatch(
                    block.style.name if block.style is not None else ""
                )
                if heading_match is not None:
                    level = int(heading_match.group(1))
                    while headings and headings[-1][0] >= level:
                        headings.pop()
                    headings.append((level, text))
                    if level == 1 and title is None:
                        title = text
                    sections.append(
                        {
                            "title": text,
                            "level": level,
                            "paragraphIndex": paragraph_index,
                        }
                    )
                    paragraph_index += 1
                    continue

                paragraphs.append(
                    ParsedParagraph(
                        text=text,
                        paragraph_index=paragraph_index,
                        section_path=tuple(
                            heading_text for _, heading_text in headings
                        ),
                    )
                )
                paragraph_index += 1
                continue

            if isinstance(block, Table):
                current_table_index = table_index
                table_index += 1
                for row_index, row in enumerate(block.rows):
                    text = _unique_cell_text(row)
                    text_index = paragraph_index
                    paragraph_index += 1
                    if not text:
                        continue
                    source_parts.append(text)
                    paragraphs.append(
                        ParsedParagraph(
                            text=text,
                            paragraph_index=text_index,
                            section_path=tuple(
                                heading_text
                                for _, heading_text in headings
                            ),
                            block_kind="table",
                            source_metadata=(
                                ("tableIndex", current_table_index),
                                ("tableRowIndex", row_index),
                            ),
                        )
                    )

        if not paragraphs:
            raise DocumentProcessingError(
                "EMPTY_DOCUMENT",
                "document does not contain any body text",
            )

        fallback_title = Path(resource.file_name).stem or resource.file_name
        if title is None and headings:
            title = headings[0][1]

        return ParsedContent(
            source_text="\n\n".join(source_parts),
            title=title or fallback_title,
            sections=tuple(sections),
            paragraphs=tuple(paragraphs),
        )


def _unique_cell_text(row: _Row) -> str:
    seen_cells: set[int] = set()
    texts: list[str] = []
    for cell in row.cells:
        cell_identity = id(cell._tc)
        if cell_identity in seen_cells:
            continue
        seen_cells.add(cell_identity)
        text = cell.text.strip()
        if text:
            texts.append(text)
    return " | ".join(texts)
