"""Format-neutral parser contracts and parser selection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from pydantic import JsonValue

from app.contracts.resources import ResourceRef


@dataclass(frozen=True, slots=True)
class ParsedParagraph:
    """A body paragraph produced by a format-specific parser."""

    text: str
    paragraph_index: int
    section_path: tuple[str, ...]
    block_kind: str = "paragraph"
    page_index: int | None = None
    slide_index: int | None = None
    bounding_box: tuple[float, float, float, float] | None = None
    source_metadata: tuple[tuple[str, JsonValue], ...] = ()


@dataclass(frozen=True, slots=True)
class ParsedContent:
    """Normalized content shared by all format-specific parsers."""

    source_text: str
    title: str
    sections: tuple[dict[str, str | int], ...]
    paragraphs: tuple[ParsedParagraph, ...]
    page_count: int | None = None
    slide_count: int | None = None
    raw_artifact_json: str | None = None
    parser_version: str | None = None
    parser_metadata: tuple[tuple[str, JsonValue], ...] = ()


class DocumentParser(Protocol):
    """Converts one supported file payload into normalized content."""

    parser_name: str
    parser_version: str
    supported_mime_types: frozenset[str]
    supported_extensions: frozenset[str]

    def parse(self, resource: ResourceRef, content: bytes) -> ParsedContent: ...


class UnsupportedMediaTypeError(LookupError):
    """No registered parser supports the resource's media type."""


class ParserRegistry:
    """Maps normalized MIME types to trustworthy parser implementations."""

    def __init__(self, *, parsers: tuple[DocumentParser, ...] = ()) -> None:
        self._by_mime_type: dict[str, DocumentParser] = {}
        for parser in parsers:
            self.register(parser)

    def register(self, parser: DocumentParser) -> None:
        for mime_type in parser.supported_mime_types:
            normalized = normalize_mime_type(mime_type)
            existing = self._by_mime_type.get(normalized)
            if existing is not None:
                raise ValueError(f"duplicate parser for MIME type: {normalized}")
            self._by_mime_type[normalized] = parser

    def resolve(self, mime_type: str) -> DocumentParser:
        normalized = normalize_mime_type(mime_type)
        parser = self._by_mime_type.get(normalized)
        if parser is None:
            raise UnsupportedMediaTypeError(
                f"unsupported media type: {mime_type}"
            )
        return parser


def normalize_mime_type(mime_type: str) -> str:
    return mime_type.split(";", 1)[0].strip().lower()
