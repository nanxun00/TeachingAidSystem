"""PPTX parser backed by python-pptx."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.exc import PackageNotFoundError
from pptx.shapes.base import BaseShape

from app.contracts.resources import ResourceRef
from app.modules.knowledge_engine.document.errors import (
    DocumentProcessingError,
)
from app.modules.knowledge_engine.document.parser import (
    ParsedContent,
    ParsedParagraph,
)

PPTX_MIME_TYPE = (
    "application/vnd.openxmlformats-officedocument."
    "presentationml.presentation"
)


class PptxParser:
    """Extracts slide titles and shape text with slide positions."""

    parser_name = "pptx"
    parser_version = "1.0.0"
    supported_mime_types = frozenset({PPTX_MIME_TYPE})
    supported_extensions = frozenset({".pptx"})

    def parse(self, resource: ResourceRef, content: bytes) -> ParsedContent:
        try:
            presentation = Presentation(BytesIO(content))
        except (
            BadZipFile,
            KeyError,
            PackageNotFoundError,
            ValueError,
        ) as exc:
            raise DocumentProcessingError(
                "PARSE_FAILED",
                "document is not a valid PPTX package",
            ) from exc

        sections: list[dict[str, str | int]] = []
        paragraphs: list[ParsedParagraph] = []
        source_parts: list[str] = []
        title: str | None = None
        paragraph_index = 0

        slides = list(presentation.slides)
        for slide_index, slide in enumerate(slides, start=1):
            title_shape = slide.shapes.title
            title_shape_id = (
                title_shape.shape_id if title_shape is not None else None
            )
            slide_title = (
                title_shape.text.strip()
                if title_shape is not None and title_shape.has_text_frame
                else ""
            )
            if slide_title:
                source_parts.append(slide_title)
                sections.append(
                    {
                        "title": slide_title,
                        "level": 1,
                        "slideIndex": slide_index,
                        "paragraphIndex": paragraph_index,
                    }
                )
                if title is None:
                    title = slide_title
                paragraph_index += 1

            for shape, shape_path in _iter_leaf_shapes(slide.shapes):
                shape_index = shape_path[0]
                if shape.shape_id == title_shape_id:
                    continue

                if shape.has_table:
                    for row_index, row in enumerate(shape.table.rows):
                        text = " | ".join(
                            cell.text.strip() for cell in row.cells
                        ).strip()
                        text_index = paragraph_index
                        paragraph_index += 1
                        if not text:
                            continue
                        source_parts.append(text)
                        paragraphs.append(
                            ParsedParagraph(
                                text=text,
                                paragraph_index=text_index,
                                section_path=(
                                    (slide_title,) if slide_title else ()
                                ),
                                block_kind="table",
                                slide_index=slide_index,
                                source_metadata=(
                                    ("shapeIndex", shape_index),
                                    ("shapePath", list(shape_path)),
                                    ("tableRowIndex", row_index),
                                ),
                            )
                        )
                    continue

                if not shape.has_text_frame:
                    continue
                for shape_paragraph_index, paragraph in enumerate(
                    shape.text_frame.paragraphs
                ):
                    text = paragraph.text.strip()
                    text_index = paragraph_index
                    paragraph_index += 1
                    if not text:
                        continue
                    source_parts.append(text)
                    paragraphs.append(
                        ParsedParagraph(
                            text=text,
                            paragraph_index=text_index,
                            section_path=(
                                (slide_title,) if slide_title else ()
                            ),
                            block_kind="shape",
                            slide_index=slide_index,
                            source_metadata=(
                                ("shapeIndex", shape_index),
                                ("shapePath", list(shape_path)),
                                (
                                    "shapeParagraphIndex",
                                    shape_paragraph_index,
                                ),
                            ),
                        )
                    )

            if slide.has_notes_slide:
                notes_text_frame = slide.notes_slide.notes_text_frame
                notes_text = (
                    notes_text_frame.text.strip()
                    if notes_text_frame is not None
                    else ""
                )
                if notes_text:
                    source_parts.append(notes_text)
                    paragraphs.append(
                        ParsedParagraph(
                            text=notes_text,
                            paragraph_index=paragraph_index,
                            section_path=(
                                (slide_title,) if slide_title else ()
                            ),
                            block_kind="notes",
                            slide_index=slide_index,
                        )
                    )
                    paragraph_index += 1

        if not paragraphs:
            raise DocumentProcessingError(
                "EMPTY_DOCUMENT",
                "presentation does not contain any body text",
            )

        fallback_title = Path(resource.file_name).stem or resource.file_name
        return ParsedContent(
            source_text="\n\n".join(source_parts),
            title=title or fallback_title,
            sections=tuple(sections),
            paragraphs=tuple(paragraphs),
            slide_count=len(slides),
        )


def _iter_leaf_shapes(
    shapes: Iterable[BaseShape],
    prefix: tuple[int, ...] = (),
) -> Iterator[tuple[BaseShape, tuple[int, ...]]]:
    for index, shape in enumerate(shapes):
        shape_path = (*prefix, index)
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _iter_leaf_shapes(shape.shapes, shape_path)
        else:
            yield shape, shape_path
