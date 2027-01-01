"""Conservative text cleaning that preserves teaching content."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from math import ceil
from typing import Literal

from pydantic import JsonValue

from app.modules.knowledge_engine.document.markdown import (
    FenceState,
    fence_transition,
)
from app.modules.knowledge_engine.document.parser import (
    ParsedContent,
    ParsedParagraph,
)

CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
ZERO_WIDTH_CHARACTERS = re.compile("[\u200b\u2060\ufeff]")
HORIZONTAL_WHITESPACE = re.compile(r"[ \t]+")
GARBLED_TEXT_CHARACTERS = re.compile("\ufffd")
CLEANING_RULE_VERSION = "1.0.0"
_NON_HEADER_FOOTER_KINDS = frozenset(
    {"notes", "table", "equation", "code", "chart", "image"}
)
_HEADER_FOOTER_BLOCK_TYPES = frozenset({"header", "footer"})


@dataclass(frozen=True, slots=True)
class CleaningConfig:
    """Rules that are safe to apply without semantic rewriting."""

    normalize_whitespace: bool = True
    remove_control_characters: bool = True
    remove_zero_width_characters: bool = True
    remove_page_numbers: bool = True
    remove_repeated_headers_footers: bool = True
    header_footer_repeat_ratio: float = 0.6
    header_footer_min_page_count: int = 3
    remove_same_page_overlapping_duplicates: bool = True
    duplicate_bbox_iou_threshold: float = 0.8
    mark_garbled_text_for_review: bool = True

    def __post_init__(self) -> None:
        if not 0 < self.header_footer_repeat_ratio <= 1:
            raise ValueError(
                "header_footer_repeat_ratio must be between 0 and 1"
            )
        if self.header_footer_min_page_count < 1:
            raise ValueError("header_footer_min_page_count must be positive")
        if not 0 < self.duplicate_bbox_iou_threshold <= 1:
            raise ValueError(
                "duplicate_bbox_iou_threshold must be between 0 and 1"
            )


@dataclass(frozen=True, slots=True)
class CleaningAction:
    """An auditable removal or manual-review decision."""

    rule_id: Literal[
        "page_number",
        "repeated_header_footer",
        "same_page_overlapping_duplicate",
        "garbled_text",
    ]
    reason: str
    text: str
    paragraph_index: int
    page_index: int | None
    slide_index: int | None
    source_metadata: tuple[tuple[str, JsonValue], ...]


@dataclass(frozen=True, slots=True)
class CleaningReport:
    """Cleaning decisions retained separately from the raw parser artifact."""

    rule_version: str
    removed: tuple[CleaningAction, ...]
    review_required: tuple[CleaningAction, ...]


@dataclass(frozen=True, slots=True)
class CleaningResult:
    """Cleaned content plus an audit report."""

    content: ParsedContent
    report: CleaningReport


def clean_parsed_content(
    parsed: ParsedContent,
    config: CleaningConfig | None = None,
) -> ParsedContent:
    return clean_parsed_content_with_report(parsed, config).content


def clean_plain_text(
    text: str,
    config: CleaningConfig | None = None,
) -> str:
    """Clean user-supplied teaching text without changing its meaning."""

    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return _clean_text(normalized, config or CleaningConfig())


def clean_parsed_content_with_report(
    parsed: ParsedContent,
    config: CleaningConfig | None = None,
) -> CleaningResult:
    rules = config or CleaningConfig()
    normalized = tuple(
        cleaned
        for paragraph in parsed.paragraphs
        if (
            cleaned := replace(
                paragraph,
                text=_clean_text(paragraph.text, rules),
                section_path=tuple(
                    _clean_text(section, rules)
                    for section in paragraph.section_path
                ),
            )
        ).text
    )
    without_page_numbers, page_number_actions = _remove_page_numbers(
        normalized,
        rules,
    )
    without_running_content, header_footer_actions = (
        _remove_repeated_headers_footers(
            without_page_numbers,
            parsed,
            rules,
        )
    )
    without_duplicates, duplicate_actions = _remove_duplicates(
        without_running_content,
        rules,
    )
    paragraphs, review_actions = _mark_garbled_text(
        without_duplicates,
        rules,
    )
    sections = tuple(
        {
            **section,
            **(
                {"title": _clean_text(str(section["title"]), rules)}
                if "title" in section
                else {}
            ),
        }
        for section in parsed.sections
    )
    title = _clean_text(parsed.title, rules)
    heading_review_actions = _garbled_heading_actions(
        title,
        sections,
        rules,
    )
    report = CleaningReport(
        rule_version=CLEANING_RULE_VERSION,
        removed=(
            *page_number_actions,
            *header_footer_actions,
            *duplicate_actions,
        ),
        review_required=(
            *heading_review_actions,
            *review_actions,
        ),
    )
    content = ParsedContent(
        source_text=_canonical_source_text(title, sections, paragraphs, rules),
        title=title or parsed.title,
        sections=sections,
        paragraphs=paragraphs,
        page_count=parsed.page_count,
        slide_count=parsed.slide_count,
        raw_artifact_json=parsed.raw_artifact_json,
        parser_version=parsed.parser_version,
        parser_metadata=parsed.parser_metadata,
    )
    return CleaningResult(content=content, report=report)


def _remove_page_numbers(
    paragraphs: tuple[ParsedParagraph, ...],
    config: CleaningConfig,
) -> tuple[tuple[ParsedParagraph, ...], tuple[CleaningAction, ...]]:
    if not config.remove_page_numbers:
        return paragraphs, ()

    kept: list[ParsedParagraph] = []
    removed: list[CleaningAction] = []
    for paragraph in paragraphs:
        metadata = _metadata_dict(paragraph)
        if metadata.get("mineruBlockType") == "page_number":
            removed.append(
                _action(
                    paragraph,
                    rule_id="page_number",
                    reason="explicit_page_number_block",
                )
            )
        else:
            kept.append(paragraph)
    return tuple(kept), tuple(removed)


def _remove_repeated_headers_footers(
    paragraphs: tuple[ParsedParagraph, ...],
    parsed: ParsedContent,
    config: CleaningConfig,
) -> tuple[tuple[ParsedParagraph, ...], tuple[CleaningAction, ...]]:
    page_count = _page_count(parsed)
    if (
        not config.remove_repeated_headers_footers
        or page_count < config.header_footer_min_page_count
    ):
        return paragraphs, ()

    candidate_indexes = _header_footer_candidates(paragraphs)
    pages_by_text: dict[str, set[int]] = {}
    for paragraph in paragraphs:
        if paragraph.paragraph_index not in candidate_indexes:
            continue
        unit = _page_unit(paragraph)
        if unit is not None:
            pages_by_text.setdefault(_comparison_text(paragraph.text), set()).add(
                unit[1]
            )

    threshold = max(
        config.header_footer_min_page_count,
        ceil(page_count * config.header_footer_repeat_ratio),
    )
    repeated_texts = {
        text
        for text, page_indexes in pages_by_text.items()
        if len(page_indexes) >= threshold
    }
    if not repeated_texts:
        return paragraphs, ()

    kept: list[ParsedParagraph] = []
    removed: list[CleaningAction] = []
    for paragraph in paragraphs:
        if (
            paragraph.paragraph_index in candidate_indexes
            and _comparison_text(paragraph.text) in repeated_texts
        ):
            removed.append(
                _action(
                    paragraph,
                    rule_id="repeated_header_footer",
                    reason=(
                        "same_text_on_at_least_three_pages_and_"
                        "sixty_percent_of_pages"
                    ),
                )
            )
        else:
            kept.append(paragraph)
    return tuple(kept), tuple(removed)


def _header_footer_candidates(
    paragraphs: tuple[ParsedParagraph, ...],
) -> set[int]:
    by_unit: dict[tuple[str, int], list[ParsedParagraph]] = {}
    candidates: set[int] = set()
    for paragraph in paragraphs:
        unit = _page_unit(paragraph)
        if unit is None:
            continue
        block_type = _metadata_dict(paragraph).get("mineruBlockType")
        if block_type in _HEADER_FOOTER_BLOCK_TYPES:
            candidates.add(paragraph.paragraph_index)
        if paragraph.block_kind not in _NON_HEADER_FOOTER_KINDS:
            by_unit.setdefault(unit, []).append(paragraph)

    for unit_paragraphs in by_unit.values():
        if unit_paragraphs:
            candidates.add(unit_paragraphs[0].paragraph_index)
            candidates.add(unit_paragraphs[-1].paragraph_index)
    return candidates


def _remove_duplicates(
    paragraphs: tuple[ParsedParagraph, ...],
    config: CleaningConfig,
) -> tuple[tuple[ParsedParagraph, ...], tuple[CleaningAction, ...]]:
    if not config.remove_same_page_overlapping_duplicates:
        return paragraphs, ()

    kept: list[ParsedParagraph] = []
    removed: list[CleaningAction] = []
    seen: dict[tuple[tuple[str, int], str], list[ParsedParagraph]] = {}
    for paragraph in paragraphs:
        unit = _page_unit(paragraph)
        if unit is None:
            kept.append(paragraph)
            continue
        key = (unit, _comparison_text(paragraph.text))
        previous = seen.get(key, [])
        if any(
            _positions_overlap(
                candidate,
                paragraph,
                config.duplicate_bbox_iou_threshold,
            )
            for candidate in previous
        ):
            removed.append(
                _action(
                    paragraph,
                    rule_id="same_page_overlapping_duplicate",
                    reason="exact_text_with_overlapping_source_position",
                )
            )
            continue
        previous.append(paragraph)
        seen[key] = previous
        kept.append(paragraph)
    return tuple(kept), tuple(removed)


def _mark_garbled_text(
    paragraphs: tuple[ParsedParagraph, ...],
    config: CleaningConfig,
) -> tuple[tuple[ParsedParagraph, ...], tuple[CleaningAction, ...]]:
    if not config.mark_garbled_text_for_review:
        return paragraphs, ()

    marked: list[ParsedParagraph] = []
    review_required: list[CleaningAction] = []
    for paragraph in paragraphs:
        metadata = _metadata_dict(paragraph)
        existing_review = metadata.get("cleaningReviewRequired") is True
        if not existing_review and not GARBLED_TEXT_CHARACTERS.search(
            paragraph.text
        ):
            marked.append(paragraph)
            continue

        reviewed = replace(
            paragraph,
            source_metadata=tuple(
                {
                    **metadata,
                    "cleaningIssue": metadata.get(
                        "cleaningIssue",
                        "garbled_text_after_ocr",
                    ),
                    "cleaningReviewRequired": True,
                }.items()
            ),
        )
        marked.append(reviewed)
        review_required.append(
            _action(
                reviewed,
                rule_id="garbled_text",
                reason="ocr_retry_did_not_recover_text",
            )
        )
    return tuple(marked), tuple(review_required)


def _garbled_heading_actions(
    title: str,
    sections: tuple[dict[str, str | int], ...],
    config: CleaningConfig,
) -> tuple[CleaningAction, ...]:
    if not config.mark_garbled_text_for_review:
        return ()

    actions: list[CleaningAction] = []
    if GARBLED_TEXT_CHARACTERS.search(title):
        actions.append(
            _text_action(
                text=title,
                paragraph_index=0,
                reason="ocr_retry_did_not_recover_title",
            )
        )
    for section in sections:
        section_title = str(section.get("title", ""))
        if not GARBLED_TEXT_CHARACTERS.search(section_title):
            continue
        actions.append(
            _text_action(
                text=section_title,
                paragraph_index=int(section.get("paragraphIndex", 0)),
                page_index=None,
                slide_index=(
                    int(section["slideIndex"])
                    if isinstance(section.get("slideIndex"), int)
                    else None
                ),
                reason="ocr_retry_did_not_recover_section_title",
            )
        )
    return tuple(actions)


def _positions_overlap(
    left: ParsedParagraph,
    right: ParsedParagraph,
    iou_threshold: float,
) -> bool:
    left_bbox = _bbox(left)
    right_bbox = _bbox(right)
    if left_bbox is not None and right_bbox is not None:
        return _bbox_iou(left_bbox, right_bbox) >= iou_threshold
    if left_bbox is not None or right_bbox is not None:
        return False
    left_position = _source_position(left)
    right_position = _source_position(right)
    return left_position is not None and left_position == right_position


def _bbox(paragraph: ParsedParagraph) -> tuple[float, float, float, float] | None:
    value = _metadata_dict(paragraph).get("mineruBoundingBox")
    if not isinstance(value, list) or len(value) != 4:
        return None
    coordinates: list[float] = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            return None
        coordinates.append(float(item))
    return tuple(coordinates)  # type: ignore[return-value]


def _bbox_iou(
    left: tuple[float, float, float, float],
    right: tuple[float, float, float, float],
) -> float:
    intersection_width = max(0.0, min(left[2], right[2]) - max(left[0], right[0]))
    intersection_height = max(
        0.0,
        min(left[3], right[3]) - max(left[1], right[1]),
    )
    intersection = intersection_width * intersection_height
    if intersection <= 0:
        return 0.0
    left_area = max(0.0, left[2] - left[0]) * max(0.0, left[3] - left[1])
    right_area = max(0.0, right[2] - right[0]) * max(0.0, right[3] - right[1])
    union = left_area + right_area - intersection
    return intersection / union if union > 0 else 0.0


def _source_position(paragraph: ParsedParagraph) -> tuple[JsonValue, ...] | None:
    metadata = _metadata_dict(paragraph)
    shape_path = metadata.get("shapePath")
    if isinstance(shape_path, list):
        return (
            "shape",
            tuple(shape_path),
            metadata.get("shapeParagraphIndex"),
            metadata.get("tableRowIndex"),
        )
    if "tableIndex" in metadata and "tableRowIndex" in metadata:
        return (
            "table",
            metadata.get("tableIndex"),
            metadata.get("tableRowIndex"),
        )
    if "mineruBlockIndex" in metadata:
        return ("mineru", metadata.get("mineruBlockIndex"))
    return None


def _page_unit(paragraph: ParsedParagraph) -> tuple[str, int] | None:
    if paragraph.page_index is not None:
        return ("page", paragraph.page_index)
    if paragraph.slide_index is not None:
        return ("slide", paragraph.slide_index)
    return None


def _page_count(parsed: ParsedContent) -> int:
    if parsed.page_count is not None:
        return parsed.page_count
    if parsed.slide_count is not None:
        return parsed.slide_count
    return len(
        {
            unit
            for paragraph in parsed.paragraphs
            if (unit := _page_unit(paragraph)) is not None
        }
    )


def _metadata_dict(paragraph: ParsedParagraph) -> dict[str, JsonValue]:
    return dict(paragraph.source_metadata)


def _comparison_text(text: str) -> str:
    return " ".join(text.split())


def _action(
    paragraph: ParsedParagraph,
    *,
    rule_id: Literal[
        "page_number",
        "repeated_header_footer",
        "same_page_overlapping_duplicate",
        "garbled_text",
    ],
    reason: str,
) -> CleaningAction:
    return CleaningAction(
        rule_id=rule_id,
        reason=reason,
        text=paragraph.text,
        paragraph_index=paragraph.paragraph_index,
        page_index=paragraph.page_index,
        slide_index=paragraph.slide_index,
        source_metadata=paragraph.source_metadata,
    )


def _text_action(
    *,
    text: str,
    paragraph_index: int,
    reason: str,
    page_index: int | None = None,
    slide_index: int | None = None,
) -> CleaningAction:
    return CleaningAction(
        rule_id="garbled_text",
        reason=reason,
        text=text,
        paragraph_index=paragraph_index,
        page_index=page_index,
        slide_index=slide_index,
        source_metadata=(),
    )


def _canonical_source_text(
    title: str,
    sections: tuple[dict[str, str | int], ...],
    paragraphs: tuple[ParsedParagraph, ...],
    config: CleaningConfig,
) -> str:
    parts = [title]
    parts.extend(
        _clean_text(str(section["title"]), config)
        for section in sections
        if "title" in section
    )
    parts.extend(paragraph.text for paragraph in paragraphs)
    return "\n\n".join(part for part in parts if part)


def _clean_text(text: str, config: CleaningConfig) -> str:
    fence: FenceState | None = None
    cleaned_lines: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.replace("\u00a0", " ")
        if config.remove_control_characters:
            line = CONTROL_CHARACTERS.sub("", line)
        if config.remove_zero_width_characters:
            line = ZERO_WIDTH_CHARACTERS.sub("", line)

        next_fence = fence_transition(line, fence)
        in_code = fence is not None or next_fence is not None
        if config.normalize_whitespace and not in_code:
            leading = line[: len(line) - len(line.lstrip())]
            body = HORIZONTAL_WHITESPACE.sub(" ", line[len(leading) :])
            line = leading + body.strip()
        cleaned_lines.append(line)
        fence = next_fence
    return "\n".join(cleaned_lines).strip()
