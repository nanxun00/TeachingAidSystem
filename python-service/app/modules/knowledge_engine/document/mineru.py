"""MinerU cloud adapter and format-neutral result conversion."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from html.parser import HTMLParser
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol

from mineru.parser import MinerUApiParser
from pydantic import SecretStr

from app.contracts.resources import ResourceRef
from app.core.config import Settings
from app.core.exceptions import DependencyUnavailableError
from app.modules.knowledge_engine.document.errors import DocumentProcessingError
from app.modules.knowledge_engine.document.parser import (
    ParsedContent,
    ParsedParagraph,
    ParserRegistry,
)


@dataclass(frozen=True, slots=True)
class MinerUParsedArtifact:
    """Official Middle JSON plus an immutable serialized raw artifact."""

    middle_json: dict[str, object]
    raw_json: str
    ocr_retry_attempted: bool = False
    ocr_retry_succeeded: bool = False


class MinerUClient(Protocol):
    def parse(
        self,
        resource: ResourceRef,
        content: bytes,
    ) -> MinerUParsedArtifact: ...


class _OfficialParser(Protocol):
    def parse(self, path: str) -> object: ...


class MinerUCloudClient:
    """Calls the official MinerU cloud parser with controlled temporary files."""

    def __init__(
        self,
        *,
        api_url: str = "https://mineru.net/api",
        api_key: str | SecretStr,
        tier: str = "standard",
        ocr_mode: str = "auto",
        include_images: bool = False,
        poll_timeout_seconds: float = 600.0,
        parser_factory: Callable[..., _OfficialParser] | None = None,
    ) -> None:
        secret = (
            api_key.get_secret_value()
            if isinstance(api_key, SecretStr)
            else api_key
        )
        factory = parser_factory or MinerUApiParser
        self._parser_factory = factory
        self._parser_options: dict[str, object] = {
            "api_url": api_url,
            "api_key": secret,
            "tier": tier,
            "ocr_mode": ocr_mode,
            "include_images": include_images,
            "poll_timeout_seconds": poll_timeout_seconds,
        }
        self._ocr_mode = ocr_mode
        self._parser = factory(
            api_url=api_url,
            api_key=secret,
            tier=tier,
            ocr_mode=ocr_mode,
            include_images=include_images,
            poll_timeout_seconds=poll_timeout_seconds,
        )

    def parse(
        self,
        resource: ResourceRef,
        content: bytes,
    ) -> MinerUParsedArtifact:
        if not content:
            raise DocumentProcessingError("EMPTY_DOCUMENT", "document is empty")
        suffix = Path(resource.file_name).suffix.lower() or _suffix_for_mime(
            resource.mime_type
        )
        with TemporaryDirectory(prefix="teaching-aid-mineru-") as directory:
            path = Path(directory) / f"document{suffix}"
            path.write_bytes(content)
            middle_json, raw_json = self._parse_file(path)
            retry_attempted = False
            retry_succeeded = False
            if (
                _supports_ocr_retry(resource)
                and self._ocr_mode != "ocr"
                and _contains_garbled_text(middle_json)
            ):
                retry_attempted = True
                ocr_parser = self._parser_factory(
                    **(self._parser_options | {"ocr_mode": "ocr"})
                )
                middle_json, raw_json = self._parse_file(
                    path,
                    parser=ocr_parser,
                )
                retry_succeeded = not _contains_garbled_text(middle_json)
        return MinerUParsedArtifact(
            middle_json=middle_json,
            raw_json=raw_json,
            ocr_retry_attempted=retry_attempted,
            ocr_retry_succeeded=retry_succeeded,
        )

    def _parse_file(
        self,
        path: Path,
        *,
        parser: _OfficialParser | None = None,
    ) -> tuple[dict[str, object], str]:
        active_parser = parser or self._parser
        try:
            result = active_parser.parse(str(path))
        except Exception as exc:
            raise _map_mineru_error(exc) from exc
        return result.to_dict(), result.to_json()


class MinerUAdapter:
    """Converts MinerU Middle JSON into the project's ParsedContent."""

    parser_name = "mineru"
    parser_version = "4.3.0"
    supported_mime_types = frozenset(
        {
            "application/pdf",
            "application/msword",
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document",
            "application/vnd.ms-powerpoint",
            "application/vnd.openxmlformats-officedocument."
            "presentationml.presentation",
            "image/png",
            "image/jpeg",
            "image/webp",
            "image/gif",
            "image/bmp",
            "image/tiff",
            "image/jp2",
        }
    )
    supported_extensions = frozenset(
        {
            ".pdf",
            ".doc",
            ".docx",
            ".ppt",
            ".pptx",
            ".png",
            ".jpg",
            ".jpeg",
            ".webp",
            ".gif",
            ".bmp",
            ".tif",
            ".tiff",
            ".jp2",
        }
    )

    def __init__(self, client: MinerUClient) -> None:
        self._client = client

    def parse(self, resource: ResourceRef, content: bytes) -> ParsedContent:
        artifact = self._client.parse(resource, content)
        pages = _list_of_dicts(artifact.middle_json.get("pages"))
        metadata = _dict_value(artifact.middle_json.get("metadata"))
        document_metadata = _dict_value(metadata.get("document"))
        producer = _dict_value(metadata.get("producer"))
        producer_version = producer.get("version")
        extensions = _dict_value(artifact.middle_json.get("extensions"))
        mineru_options = _dict_value(extensions.get("mineru"))
        parser_metadata: list[tuple[str, object]] = []
        tier = mineru_options.get("tier")
        parse_mode = mineru_options.get("parse_mode")
        if isinstance(tier, str):
            parser_metadata.append(("mineruTier", tier))
        if isinstance(parse_mode, str):
            parser_metadata.append(("mineruParseMode", parse_mode))
        if isinstance(producer_version, str):
            parser_metadata.append(
                ("mineruProducerVersion", producer_version)
            )
        if artifact.ocr_retry_attempted:
            parser_metadata.append(("mineruOcrRetryAttempted", True))
            parser_metadata.append(
                ("mineruOcrRetrySucceeded", artifact.ocr_retry_succeeded)
            )
        headings: list[tuple[int, str]] = []
        paragraphs: list[ParsedParagraph] = []
        sections: list[dict[str, str | int]] = []
        source_parts: list[str] = []
        title: str | None = None
        first_heading: str | None = None
        paragraph_index = 0
        is_slides = resource.resource_type == "SLIDES"

        for page_number, page in enumerate(pages, start=1):
            page_index = _int_value(page.get("page_idx"), default=page_number - 1) + 1
            for block in _list_of_dicts(page.get("blocks")):
                block_index = _int_value(block.get("index"), default=paragraph_index)
                block_type = str(block.get("type", "unknown"))
                text = _block_text(block).strip()
                if block_type in {"doc_title", "paragraph_title"} and text:
                    level = _int_value(
                        block.get("level"),
                        default=1 if block_type == "doc_title" else 2,
                    )
                    while headings and headings[-1][0] >= level:
                        headings.pop()
                    headings.append((level, text))
                    if first_heading is None:
                        first_heading = text
                    if block_type == "doc_title" and title is None:
                        title = text
                    sections.append(
                        {
                            "title": text,
                            "level": level,
                            "paragraphIndex": paragraph_index,
                        }
                    )
                    source_parts.append(text)
                    paragraph_index += 1
                    continue

                if text:
                    source_parts.append(text)
                    bounding_box = _bounding_box(block.get("bbox"))
                    metadata: list[tuple[str, object]] = [
                        ("mineruBlockIndex", block_index),
                        ("mineruBlockType", block_type),
                    ]
                    if bounding_box is not None:
                        metadata.append(
                            ("mineruBoundingBox", list(bounding_box))
                        )
                    paragraphs.append(
                        ParsedParagraph(
                            text=text,
                            paragraph_index=paragraph_index,
                            section_path=tuple(
                                heading for _, heading in headings
                            ),
                            block_kind=(
                                "notes"
                                if is_slides
                                and block_type == "page_footnote"
                                else _block_kind(block_type)
                            ),
                            page_index=None if is_slides else page_index,
                            slide_index=page_index if is_slides else None,
                            bounding_box=bounding_box,
                            source_metadata=tuple(metadata),
                        )
                    )
                paragraph_index += 1

        metadata_title = document_metadata.get("title")
        if title is None and isinstance(metadata_title, str):
            if metadata_title.strip() and metadata_title != "untitled":
                title = metadata_title.strip()
        if title is None:
            title = first_heading
        fallback_title = Path(resource.file_name).stem or resource.file_name
        page_count = len(pages)
        return ParsedContent(
            source_text="\n\n".join(source_parts),
            title=title or fallback_title,
            sections=tuple(sections),
            paragraphs=tuple(paragraphs),
            page_count=None if is_slides else page_count,
            slide_count=page_count if is_slides else None,
            raw_artifact_json=artifact.raw_json,
            parser_version=(
                producer_version
                if isinstance(producer_version, str)
                else None
            ),
            parser_metadata=tuple(parser_metadata),
        )


def build_mineru_registry(
    settings: Settings,
    *,
    parser_factory: Callable[..., _OfficialParser] | None = None,
) -> ParserRegistry:
    if settings.mineru_api_key is None:
        raise ValueError("MINERU_API_KEY must be configured")
    client = MinerUCloudClient(
        api_url=str(settings.mineru_api_url),
        api_key=settings.mineru_api_key,
        tier=settings.mineru_tier,
        ocr_mode=settings.mineru_ocr_mode,
        include_images=settings.mineru_include_images,
        poll_timeout_seconds=settings.mineru_poll_timeout_seconds,
        parser_factory=parser_factory,
    )
    return ParserRegistry(parsers=(MinerUAdapter(client),))


class _HTMLTextCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        if tag in {"td", "th", "tr", "p", "li"}:
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"td", "th", "tr", "p", "li"}:
            self.parts.append(" ")


def _block_text(block: dict[str, object]) -> str:
    block_type = str(block.get("type", ""))
    content = block.get("content")
    if block_type == "equation" and isinstance(content, str):
        return f"$${content}$$"
    if block_type in {
        "table_body",
        "image_body",
        "chart_body",
        "code_body",
        "algorithm_body",
    }:
        return _special_text(content)
    if block_type in {"table", "image", "chart", "code"} and isinstance(
        content, list
    ):
        return " ".join(
            text
            for item in content
            if isinstance(item, dict)
            if (text := _block_text(item))
        ).strip()
    if block_type in {
        "text",
        "ref_text",
        "doc_title",
        "paragraph_title",
        "header",
        "footer",
        "page_number",
        "aside_text",
        "page_footnote",
        "image_caption",
        "image_footnote",
        "table_caption",
        "table_footnote",
        "chart_caption",
        "chart_footnote",
        "code_caption",
        "code_footnote",
    }:
        return _content_text(content)
    if isinstance(content, list):
        pieces = [
            _span_text(item)
            if isinstance(item, dict) and "type" in item
            else _block_text(item)
            for item in content
            if isinstance(item, dict)
        ]
        return " ".join(piece for piece in pieces if piece).strip()
    if isinstance(content, str):
        return content.strip()
    return ""


def _span_text(span: dict[str, object]) -> str:
    span_type = str(span.get("type", ""))
    content = span.get("content")
    if span_type == "equation_inline" and isinstance(content, str):
        return f"${content}$"
    if span_type == "hyperlink":
        return _content_text(content)
    return _content_text(content)


def _content_text(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            _span_text(item)
            for item in content
            if isinstance(item, dict)
        ).strip()
    return ""


def _special_text(content: object) -> str:
    if not isinstance(content, str):
        return _content_text(content)
    collector = _HTMLTextCollector()
    collector.feed(content)
    return " ".join("".join(collector.parts).split())


def _block_kind(block_type: str) -> str:
    if block_type == "table":
        return "table"
    if block_type == "image":
        return "image"
    if block_type == "chart":
        return "chart"
    if block_type == "equation":
        return "equation"
    if block_type == "code":
        return "code"
    return "paragraph"


def _dict_value(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def _list_of_dicts(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def _int_value(value: object, *, default: int) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else default


def _bounding_box(
    value: object,
) -> tuple[float, float, float, float] | None:
    if not isinstance(value, list) or len(value) != 4:
        return None
    coordinates: list[float] = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            return None
        coordinate = float(item)
        if not isfinite(coordinate):
            return None
        coordinates.append(coordinate)
    return tuple(coordinates)  # type: ignore[return-value]


def _suffix_for_mime(mime_type: str) -> str:
    return {
        "application/pdf": ".pdf",
        "application/msword": ".doc",
        "application/vnd.openxmlformats-officedocument."
        "wordprocessingml.document": ".docx",
        "application/vnd.ms-powerpoint": ".ppt",
        "application/vnd.openxmlformats-officedocument."
        "presentationml.presentation": ".pptx",
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/webp": ".webp",
        "image/gif": ".gif",
        "image/bmp": ".bmp",
        "image/tiff": ".tiff",
        "image/jp2": ".jp2",
    }.get(mime_type.split(";", 1)[0].strip().lower(), ".bin")


def _map_mineru_error(error: Exception) -> Exception:
    code = getattr(error, "code", None)
    if code in {
        "invalid_api_key",
        "feature_requires_api_key",
        "remote_not_allowed",
        "remote_timeout",
        "remote_unreachable",
        "quota_exceeded",
        "rate_limit_exceeded",
        "server_shutting_down",
        "upstream_unreachable",
    }:
        return DependencyUnavailableError(
            f"MinerU API unavailable: {code}"
        )
    if code in {"file_corrupted", "parse_failed"}:
        return DocumentProcessingError(
            "PARSE_FAILED",
            f"MinerU could not parse document: {code}",
        )
    if code == "file_encrypted":
        return DocumentProcessingError(
            "ENCRYPTED_DOCUMENT",
            "MinerU reported an encrypted document",
        )
    if code == "file_type_unsupported":
        return DocumentProcessingError(
            "UNSUPPORTED_MEDIA_TYPE",
            "MinerU does not support this file type",
        )
    return DependencyUnavailableError("MinerU parsing request failed")


def _supports_ocr_retry(resource: ResourceRef) -> bool:
    mime_type = resource.mime_type.split(";", 1)[0].strip().lower()
    return mime_type == "application/pdf" or mime_type.startswith("image/")


def _contains_garbled_text(value: object) -> bool:
    if isinstance(value, str):
        return "\ufffd" in value
    if isinstance(value, list):
        return any(_contains_garbled_text(item) for item in value)
    if isinstance(value, dict):
        return any(_contains_garbled_text(item) for item in value.values())
    return False
