"""Deterministic parsing and chunking for text-based teaching resources."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from app.contracts.resources import (
    ParsedDocument,
    ResourceRef,
    SourceLocator,
)
from app.modules.knowledge_engine.schemas import (
    DocumentChunk,
    DocumentChunkSet,
)
from app.modules.knowledge_engine.document.errors import (
    DocumentProcessingError,
)
from app.modules.knowledge_engine.document.cleaning import (
    CleaningReport,
    clean_parsed_content_with_report,
)
from app.modules.knowledge_engine.document.conversion import (
    is_legacy_office_resource,
)
from app.modules.knowledge_engine.document.docx_parser import DocxParser
from app.modules.knowledge_engine.document.parser import (
    DocumentParser,
    ParsedParagraph,
    ParserRegistry,
    UnsupportedMediaTypeError,
    normalize_mime_type,
)
from app.modules.knowledge_engine.document.pptx_parser import PptxParser
from app.modules.knowledge_engine.document.text_parser import (
    TextMarkdownParser,
)

DEFAULT_PARSER_REGISTRY = ParserRegistry(
    parsers=(
        TextMarkdownParser(),
        DocxParser(),
        PptxParser(),
    )
)
CHUNKER_NAME = "text-window"
CHUNKER_ALGORITHM_VERSION = "1.0.0"
_BOUNDARY_CHARACTERS = frozenset("。！？!?，,；;：:\n ")
_PROTECTED_TOKEN = re.compile(
    r"(?<!\w)(?:[A-Za-z]\.){2,}|(?<!\d)\d+\.\d+(?!\d)"
)
_ABBREVIATION_END = re.compile(r"(?:[A-Za-z]\.){2,}$")


@dataclass(frozen=True, slots=True)
class ChunkingConfig:
    """Configuration that participates in deterministic chunk identity."""

    max_chars: int = 1_200
    overlap_chars: int = 120
    min_chars: int = 1

    def __post_init__(self) -> None:
        if self.min_chars < 1:
            raise ValueError("min_chars must be positive")
        if self.max_chars < self.min_chars:
            raise ValueError("max_chars must be greater than or equal to min_chars")
        if not 0 <= self.overlap_chars < self.max_chars:
            raise ValueError("overlap_chars must be smaller than max_chars")


@dataclass(frozen=True, slots=True)
class DocumentProcessingResult:
    """A parsed document and its ordered chunks."""

    document: ParsedDocument
    chunk_set: DocumentChunkSet
    chunks: tuple[DocumentChunk, ...]
    raw_artifact_json: str | None = None
    cleaning_report: CleaningReport | None = None


def process_text_resource(
    resource: ResourceRef,
    content: bytes,
    *,
    created_at: datetime,
    chunking: ChunkingConfig | None = None,
) -> DocumentProcessingResult:
    """Backward-compatible entry point for text and Markdown resources."""

    return process_resource(
        resource,
        content,
        created_at=created_at,
        chunking=chunking,
        registry=DEFAULT_PARSER_REGISTRY,
    )


def process_resource(
    resource: ResourceRef,
    content: bytes,
    *,
    created_at: datetime,
    chunking: ChunkingConfig | None = None,
    registry: ParserRegistry | None = None,
) -> DocumentProcessingResult:
    """Select a parser and create traceable document chunks.

    This function performs no I/O or authorization. Callers must obtain
    authorized bytes through the platform integration boundary.
    """

    parser_registry = registry or DEFAULT_PARSER_REGISTRY
    extension = Path(resource.file_name).suffix.lower()
    normalized_mime = normalize_mime_type(resource.mime_type)

    try:
        parser: DocumentParser = parser_registry.resolve(resource.mime_type)
    except UnsupportedMediaTypeError as exc:
        if is_legacy_office_resource(resource):
            raise DocumentProcessingError(
                "LEGACY_FORMAT_REQUIRES_CONVERSION",
                "legacy Office files must be converted to DOCX or PPTX",
            ) from exc
        raise DocumentProcessingError(
            "UNSUPPORTED_MEDIA_TYPE",
            str(exc),
        ) from exc

    if is_legacy_office_resource(resource) and (
        extension not in parser.supported_extensions
        or normalized_mime not in parser.supported_mime_types
    ):
        raise DocumentProcessingError(
            "LEGACY_FORMAT_REQUIRES_CONVERSION",
            "legacy Office files must be converted to DOCX or PPTX",
        )

    if extension and extension not in parser.supported_extensions:
        raise DocumentProcessingError(
            "MIME_EXTENSION_MISMATCH",
            f"file extension {extension} does not match "
            f"media type {resource.mime_type}",
        )

    cleaning = clean_parsed_content_with_report(parser.parse(resource, content))
    parsed = cleaning.content
    if not parsed.paragraphs:
        raise DocumentProcessingError(
            "EMPTY_DOCUMENT",
            "document does not contain any body text",
        )

    config = chunking or ChunkingConfig()
    parser_version = parsed.parser_version or parser.parser_version
    source_hash = _sha256(parsed.source_text)
    document_id = _stable_id(
        "doc",
        resource.resource_id,
        _version_identity(resource.resource_version),
        source_hash,
        parser.parser_name,
        parser_version,
    )
    timestamp = _ensure_utc(created_at)
    chunk_config_hash = chunking_profile_fingerprint(config)
    chunk_set_id = _stable_id(
        "chunkset",
        document_id,
        CHUNKER_NAME,
        CHUNKER_ALGORITHM_VERSION,
        chunk_config_hash,
    )
    document = ParsedDocument(
        document_id=document_id,
        resource_id=resource.resource_id,
        resource_version=resource.resource_version,
        course_id=resource.course_id,
        parser_name=parser.parser_name,
        parser_version=parser_version,
        status="SUCCEEDED",
        title=parsed.title,
        sections=list(parsed.sections),
        page_count=parsed.page_count,
        slide_count=parsed.slide_count,
        transcript_ref=None,
        created_at=timestamp,
    )
    chunk_set = DocumentChunkSet(
        chunk_set_id=chunk_set_id,
        document_id=document_id,
        resource_id=resource.resource_id,
        resource_version=resource.resource_version,
        course_id=resource.course_id,
        chunker_name=CHUNKER_NAME,
        chunker_version=CHUNKER_ALGORITHM_VERSION,
        chunk_config_hash=chunk_config_hash,
        status="READY",
        created_at=timestamp,
        activated_at=None,
    )
    chunks = _chunk_paragraphs(
        resource=resource,
        document_id=document_id,
        chunk_set=chunk_set,
        paragraphs=parsed.paragraphs,
        parser_metadata=parsed.parser_metadata,
        config=config,
        created_at=timestamp,
    )
    return DocumentProcessingResult(
        document=document,
        chunk_set=chunk_set,
        chunks=tuple(chunks),
        raw_artifact_json=parsed.raw_artifact_json,
        cleaning_report=cleaning.report,
    )


def _chunk_paragraphs(
    *,
    resource: ResourceRef,
    document_id: str,
    chunk_set: DocumentChunkSet,
    paragraphs: tuple[ParsedParagraph, ...],
    parser_metadata: tuple[tuple[str, JsonValue], ...],
    config: ChunkingConfig,
    created_at: datetime,
) -> list[DocumentChunk]:
    chunks: list[DocumentChunk] = []
    for paragraph in paragraphs:
        for content in _split_text(paragraph.text, config):
            content_hash = _sha256(content)
            chunk_index = len(chunks)
            source_locator = SourceLocator(
                page_start=paragraph.page_index,
                page_end=paragraph.page_index,
                slide_start=paragraph.slide_index,
                slide_end=paragraph.slide_index,
                paragraph_index=paragraph.paragraph_index,
                bounding_box=(
                    list(paragraph.bounding_box)
                    if paragraph.bounding_box is not None
                    else None
                ),
            )
            chunk_id = _stable_id(
                "chunk",
                document_id,
                chunk_set.chunk_set_id,
                chunk_set.chunk_config_hash,
                str(chunk_index),
                content_hash,
                source_locator.model_dump_json(),
                CHUNKER_NAME,
                CHUNKER_ALGORITHM_VERSION,
            )
            chunks.append(
                DocumentChunk(
                    chunk_id=chunk_id,
                    chunk_set_id=chunk_set.chunk_set_id,
                    chunk_config_hash=chunk_set.chunk_config_hash,
                    resource_id=resource.resource_id,
                    resource_version=resource.resource_version,
                    document_id=document_id,
                    course_id=resource.course_id,
                    chapter_id=resource.chapter_id,
                    parent_chunk_id=None,
                    chunk_index=chunk_index,
                    content=content,
                    content_hash=content_hash,
                    section_path=list(paragraph.section_path) or None,
                    source_locator=source_locator,
                    chunker_name=CHUNKER_NAME,
                    chunker_version=CHUNKER_ALGORITHM_VERSION,
                    metadata={
                        "sourceBlockKind": paragraph.block_kind,
                        **dict(parser_metadata),
                        **dict(paragraph.source_metadata),
                    },
                    created_at=created_at,
                )
            )
    return chunks


def chunking_profile_fingerprint(config: ChunkingConfig) -> str:
    payload = {
        "algorithm": CHUNKER_NAME,
        "algorithmVersion": CHUNKER_ALGORITHM_VERSION,
        "maxChars": config.max_chars,
        "minChars": config.min_chars,
        "overlapChars": config.overlap_chars,
    }
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def split_text_windows(
    text: str,
    config: ChunkingConfig | None = None,
) -> tuple[str, ...]:
    """Expose the document chunker for bounded text-only AI inputs."""

    return tuple(_split_text(text, config or ChunkingConfig()))


def _split_text(text: str, config: ChunkingConfig) -> list[str]:
    if len(text) <= config.max_chars:
        return [text]

    windows: list[tuple[int, int]] = []
    start = 0
    while start < len(text):
        end = min(start + config.max_chars, len(text))
        if end < len(text):
            boundary = _find_boundary(
                text,
                start,
                end,
                config.min_chars,
            )
            if boundary is not None:
                end = boundary

        if end <= start:
            end = min(start + config.max_chars, len(text))
        windows.append((start, end))
        if end >= len(text):
            break

        next_start = max(end - config.overlap_chars, start + 1)
        while next_start < len(text) and text[next_start].isspace():
            next_start += 1
        start = next_start

    while len(windows) >= 2:
        tail_start, tail_end = windows[-1]
        if len(text[tail_start:tail_end].strip()) >= config.min_chars:
            break
        previous_start, _ = windows[-2]
        windows[-2:] = [(previous_start, tail_end)]

    return [
        piece
        for start, end in windows
        if (piece := text[start:end].strip())
    ]


def _find_boundary(
    text: str,
    start: int,
    end: int,
    min_chars: int,
) -> int | None:
    search_start = start + min_chars - 1
    candidates = [
        index + 1
        for index in range(search_start, end)
        if _is_safe_boundary(text, index)
    ]
    protected_start = _protected_token_start(text, start, end)
    if protected_start is not None and protected_start >= start + min_chars:
        candidates.append(protected_start)
    return max(candidates, default=None)


def _is_safe_boundary(text: str, index: int) -> bool:
    character = text[index]
    if character in _BOUNDARY_CHARACTERS:
        return True
    if character != ".":
        return False

    previous = text[index - 1] if index > 0 else ""
    following = text[index + 1] if index + 1 < len(text) else ""
    if previous.isdigit() and following.isdigit():
        return False
    if previous.isalpha() and following.isalpha():
        return False
    prefix = text[max(0, index - 15) : index + 1]
    if _ABBREVIATION_END.search(prefix) and following.isalpha():
        return False
    return True


def _protected_token_start(
    text: str,
    start: int,
    end: int,
) -> int | None:
    search_end = min(len(text), end + 64)
    for match in _PROTECTED_TOKEN.finditer(text, start, search_end):
        if match.start() < end < match.end():
            return match.start()
    return None


def _stable_id(prefix: str, *parts: str) -> str:
    digest = hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()
    return f"{prefix}-{digest[:32]}"


def _version_identity(version: str | int) -> str:
    return f"{type(version).__name__}:{version}"


def _sha256(value: str) -> str:
    return f"sha256:{hashlib.sha256(value.encode('utf-8')).hexdigest()}"


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("created_at must include a timezone")
    return value.astimezone(UTC)
