"""从标准文档块抽取知识点候选。

抽取只做候选识别：名称、别名、定义、章节归属、来源和置信度。是否成为“已确认”
知识点由构建工作流按阈值和策略决定，抽取器本身不产生教师已确认的结论。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Final

from app.contracts.resources import DocumentChunk
from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.extraction.segments import (
    normalize_spacing,
    split_heading_lines,
    split_sentences,
)
from app.modules.knowledge_graph.schemas import (
    ExtractionProvenance,
    PointCandidate,
    SourceReference,
)

RULE_EXTRACTOR: Final = "rule-definition"
RULE_EXTRACTOR_VERSION: Final = "1.0.0"

_MAX_DESCRIPTION = 160
# 含连接词的小节标题通常是多主题标签（如“队列与字符串”），不作为单一知识点。
_CONJUNCTIONS: Final = ("与", "和", "及", "、", "或")
# 这些后缀的标题更像小节标签（如“图的基本概念”），不是知识点本身。
_GENERIC_HEADING_SUFFIXES: Final = (
    "基本概念",
    "的概念",
    "基本结构",
    "存储",
    "遍历",
    "排序",
    "应用",
    "概述",
    "简介",
    "小结",
    "基础",
    "协议",
    "系统",
    "管理",
    "传输",
    "查询",
    "结构",
)

# 术语字符集排除句读与括号，允许名称内部有空格（如“TCP 报文格式”）。
_TERM = r"[^，,。；;：:（()）、\s][^，,。；;：:（()）、]{0,23}"
_ALIAS_GROUP = r"(?:[（(](?P<alias>[^）)]{1,30})[）)])?"


@dataclass(frozen=True, slots=True)
class DefinitionPattern:
    """一条定义句式；`weight` 是基础置信度，随后按章节与重复度校正。"""

    pattern: re.Pattern[str]
    weight: float


_PATTERNS: Final[tuple[DefinitionPattern, ...]] = (
    DefinitionPattern(
        re.compile(rf"(?P<term>{_TERM})\s*{_ALIAS_GROUP}\s*(?:是指|指的是)(?:一种|一类|一个)?"),
        0.90,
    ),
    DefinitionPattern(
        re.compile(rf"所谓(?P<term>{_TERM})\s*[，,]?\s*(?:是指|是|即)"),
        0.90,
    ),
    DefinitionPattern(
        re.compile(rf"(?P<term>{_TERM})\s*(?:定义为|定义如下[:：]?)"),
        0.88,
    ),
    DefinitionPattern(
        re.compile(
            rf"(?P<term>{_TERM})\s*{_ALIAS_GROUP}\s*(?:是|为)"
            r"(?:一种|一类|一个)(?P<desc>[^。；;]{1,120})"
        ),
        0.78,
    ),
    DefinitionPattern(
        re.compile(rf"^(?P<term>{_TERM})\s*[：:](?P<desc>[^。；;]{1,120})"),
        0.80,
    ),
    DefinitionPattern(
        re.compile(
            r"(?P<term>[A-Za-z][A-Za-z0-9 _\-]{1,30})\s+(?:is|refers to)\s+"
            r"(?P<desc>[^.;]{1,120})",
            re.IGNORECASE,
        ),
        0.75,
    ),
)


@dataclass(slots=True)
class _Accumulated:
    """块内合并用的中间结构：同名候选只保留证据和最高置信度。"""

    name: str
    aliases: list[str] = field(default_factory=list)
    descriptions: list[str] = field(default_factory=list)
    confidence: float = 0.0
    section_path: tuple[str, ...] = ()

    def observe(
        self, *, aliases: tuple[str, ...], description: str | None, score: float
    ) -> None:
        for alias in aliases:
            if norm.name_key(alias) != norm.name_key(self.name) and alias not in self.aliases:
                self.aliases.append(alias)
        if description:
            self.descriptions.append(description)
        self.confidence = max(self.confidence, score)

    @property
    def description(self) -> str | None:
        if not self.descriptions:
            return None
        # 取信息量最大的一条，长度相同时保留先出现者。
        return max(self.descriptions, key=len)

    def to_candidate(
        self,
        *,
        course_id: str,
        chapter_id: str | None,
        source: SourceReference,
        provenance: ExtractionProvenance,
        occurrence_bonus: float,
        heading_bonus: float,
    ) -> PointCandidate:
        confidence = min(
            0.95, round(self.confidence + occurrence_bonus + heading_bonus, 3)
        )
        return PointCandidate(
            course_id=course_id,
            name=self.name,
            aliases=tuple(self.aliases),
            description=(self.description or "")[:_MAX_DESCRIPTION] or None,
            chapter_id=chapter_id,
            section_path=self.section_path,
            confidence=confidence,
            source_references=(source,),
            extraction=provenance,
        )


def _clean_term(text: str) -> str:
    return norm.normalize_display_name(text.strip(" 　\t，,。；;：:、"))


def _description_tail(sentence: str, end: int) -> str | None:
    tail = sentence[end:].strip(" 　，,。；;：:、")
    return tail[:_MAX_DESCRIPTION] or None


def _alias_from_group(raw: str | None) -> str | None:
    """只接受形如英文缩写或别名的括号内容，避免把解释性短语当成别名。"""
    if not raw:
        return None
    alias = _clean_term(raw)
    if not alias or not any(char.isascii() and char.isalpha() for char in alias):
        return None
    return alias


def _observe_sentence(
    sentence: str,
    accumulated: dict[str, _Accumulated],
    *,
    section_path: tuple[str, ...],
) -> None:
    for definition in _PATTERNS:
        for match in definition.pattern.finditer(sentence):
            groups = match.groupdict()
            raw_term = groups.get("term") or ""
            name, inline_aliases = norm.split_name_and_aliases(raw_term)
            aliases = list(inline_aliases)
            alias = _alias_from_group(groups.get("alias"))
            if alias and norm.name_key(alias) != norm.name_key(name):
                aliases.append(alias)
            if not norm.is_valid_term(name):
                continue
            description = _description_tail(sentence, match.end())
            captured = groups.get("desc")
            if isinstance(captured, str) and captured.strip():
                description = captured.strip(" 　，,。；;：:、")[:_MAX_DESCRIPTION]
            key = norm.name_key(name)
            entry = accumulated.get(key)
            if entry is None:
                entry = _Accumulated(name=name, section_path=section_path)
                accumulated[key] = entry
            entry.observe(
                aliases=tuple(aliases), description=description, score=definition.weight
            )


def extract_point_candidates(
    chunk: DocumentChunk,
    *,
    extractor: str = RULE_EXTRACTOR,
    extractor_version: str = RULE_EXTRACTOR_VERSION,
) -> tuple[list[PointCandidate], list[str]]:
    """抽取单个文档块的知识点候选，返回候选与告警。"""
    warnings: list[str] = []
    content = chunk.content or ""
    if not content.strip():
        return [], [f"empty chunk content: {chunk.chunk_id}"]

    section_path = tuple(chunk.section_path or ())
    source = SourceReference.from_chunk(chunk)
    provenance = ExtractionProvenance(
        extractor=extractor, extractor_version=extractor_version
    )

    accumulated: dict[str, _Accumulated] = {}
    structural: list[str] = []
    if section_path:
        structural.append(section_path[-1])
    heading_lines, body = split_heading_lines(content)
    body = normalize_spacing(body or content)
    structural.extend(heading_lines)

    for title in structural:
        name, aliases = norm.split_name_and_aliases(title)
        if any(mark in name for mark in _CONJUNCTIONS):
            continue
        if any(
            name.endswith(suffix) and len(name) > len(suffix) + 1
            for suffix in _GENERIC_HEADING_SUFFIXES
        ):
            continue
        if not norm.is_valid_term(name):
            continue
        key = norm.name_key(name)
        entry = accumulated.get(key)
        if entry is None:
            entry = _Accumulated(name=name, section_path=section_path)
            accumulated[key] = entry
        entry.observe(aliases=aliases, description=None, score=0.86)

    for sentence in split_sentences(body or content):
        _observe_sentence(sentence, accumulated, section_path=section_path)

    if not accumulated:
        warnings.append(f"no knowledge point candidate: {chunk.chunk_id}")

    body_key = norm.name_key(body or content)
    candidates: list[PointCandidate] = []
    for key, entry in accumulated.items():
        occurrences = body_key.count(key) if key else 0
        occurrence_bonus = min(0.06, 0.02 * max(0, occurrences - 1))
        heading_bonus = (
            0.05
            if any(norm.name_key(title) == key for title in structural)
            else 0.0
        )
        candidates.append(
            entry.to_candidate(
                course_id=chunk.course_id,
                chapter_id=chunk.chapter_id,
                source=source,
                provenance=provenance,
                occurrence_bonus=occurrence_bonus,
                heading_bonus=heading_bonus,
            )
        )

    candidates.sort(key=lambda item: (-item.confidence, item.name))
    return candidates, warnings
