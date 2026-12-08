"""从文档块抽取知识点之间的关系候选。

关系端点先按名称收集，随后由构建工作流解析到规范知识点 ID。命中端点无法解析
时不会凭空生成一条边，而是计入告警；这样“没有来源和端点的关系”不会进入图谱。
`SUCCESSOR`、`PART_OF` 作为输入写法保留，入库前由语义层折叠为反向规范边。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from app.contracts.resources import DocumentChunk
from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.extraction.segments import (
    normalize_spacing,
    split_sentences,
)
from app.modules.knowledge_graph.schemas import (
    ExtractionProvenance,
    RelationCandidate,
    RelationType,
    SourceReference,
)

RULE_EXTRACTOR: Final = "rule-relation"
RULE_EXTRACTOR_VERSION: Final = "1.0.0"

_MAX_EVIDENCE = 200
_ENDPOINT_TRIM: Final = " 　\t的等了及与和、，,。；;：:于"
_LEADING_VERBS: Final = re.compile(r"^(?:在)?(?:学习|理解|掌握|了解|先|再|并|也|然后|首先)+")
_TRAILING_GLUE: Final = re.compile(
    r"(?:是|为|属于|的|了|必须|需要|应当|应该|可以|可能|通常|一般|和|与|及|之)+$"
)
# 截取到句子片段时通常包含这些标记词，说明端点不是知识点名称。
_BAD_INFIX: Final = (
    "是指",
    "是一种",
    "通过",
    "必须",
    "需要",
    "可以",
    "属于",
    "包括",
    "包含",
    "分为",
    "分成",
    "并且",
    "以及",
)
_MAX_ENDPOINT_LENGTH: Final = 12
_MAX_EVIDENCE_LENGTH: Final = 200
# 通用端点：不含句读与括号，允许名称内部有空格（如“IP 地址”“TCP 报文格式”）。
_E = r"[^，,。；;、：:（()）\s][^，,。；;、：:（()）]{0,19}"
# 短端点：额外排除“的”，用于“X 是 Y 的实现基础”这类句式。
_S = r"[^，,。；;、：:（()）\s的][^，,。；;、：:（()）的]{0,19}"


@dataclass(frozen=True, slots=True)
class RelationPattern:
    """一条关系句式；`multi_target` 表示目标侧可能是并列列表。"""

    relation_type: RelationType
    pattern: re.Pattern[str]
    weight: float
    multi_target: bool = False


_PATTERNS: Final[tuple[RelationPattern, ...]] = (
    # 先修：起点是终点的先修知识。
    RelationPattern(
        RelationType.PREREQUISITE,
        re.compile(
            rf"(?P<target>{_E})的(?:先修|前置)(?:知识|课程|内容)(?:是|为)[:：]?"
            rf"(?P<source>{_E})"
        ),
        0.92,
    ),
    RelationPattern(
        RelationType.PREREQUISITE,
        re.compile(
            rf"(?:在学习|学习|理解|掌握)(?P<target>{_E})之?前[，,]?"
            rf"(?:需要|须|应|必须)?(?:先)?(?:掌握|学习|了解|理解)(?P<source>{_E})"
        ),
        0.90,
    ),
    RelationPattern(
        RelationType.PREREQUISITE,
        re.compile(
            rf"(?P<target>{_E})(?:之前|以前)[，,]?(?:需要|须|应|必须)?"
            rf"(?:首先|先)?(?:掌握|学习|了解|理解)(?P<source>{_E})"
        ),
        0.90,
    ),
    RelationPattern(
        RelationType.PREREQUISITE,
        re.compile(rf"(?P<source>{_E})(?:是|作为)(?P<target>{_E})的(?:先修|基础|前提)"),
        0.88,
    ),
    RelationPattern(
        RelationType.PREREQUISITE,
        re.compile(
            rf"(?P<source>{_E})是(?P<target>{_S})的(?:实现|应用|理论)?(?:基础|前提|先修)"
        ),
        0.84,
    ),
    RelationPattern(
        RelationType.PREREQUISITE,
        re.compile(rf"(?P<target>{_E})(?:依赖于|依赖)(?P<source>{_E})"),
        0.80,
    ),
    RelationPattern(
        RelationType.PREREQUISITE,
        re.compile(rf"(?P<target>{_E})建立在(?P<source>{_E})的?基础上?"),
        0.85,
    ),
    # 后继与从属是输入写法，入库前折叠为反向的规范边。
    RelationPattern(
        RelationType.SUCCESSOR,
        re.compile(rf"(?P<source>{_E})(?:是|为)(?P<target>{_E})的后继(?:知识|内容)?"),
        0.88,
    ),
    RelationPattern(
        RelationType.PART_OF,
        re.compile(rf"(?P<source>{_E})(?:属于|从属于)(?P<target>{_E})"),
        0.84,
    ),
    # 包含：起点是整体，目标侧可为并列子项。
    RelationPattern(
        RelationType.CONTAINS,
        re.compile(
            rf"(?P<source>{_E})(?:包括|包含|涵盖|分为|分成)[:：]?(?P<targets>[^。；;]{{2,60}})"
        ),
        0.88,
        multi_target=True,
    ),
    RelationPattern(
        RelationType.CONTAINS,
        re.compile(
            rf"(?P<target>{_E})是(?P<source>{_E})的"
            r"(?:一种|一类|一个部分|组成部分|子类|子概念)"
        ),
        0.88,
    ),
    # 相关与并列是对称语义。
    RelationPattern(
        RelationType.RELATED,
        re.compile(
            rf"(?P<source>{_E})(?:与|和|跟)(?P<target>{_E})(?:密切)?(?:相关|有关联|有联系)"
        ),
        0.72,
    ),
    RelationPattern(
        RelationType.RELATED,
        re.compile(
            rf"(?P<source>{_E})(?:与|和)(?P<target>{_E})(?:之间)?(?:存在)?(?:联系|关联)"
        ),
        0.70,
    ),
    RelationPattern(
        RelationType.PARALLEL,
        re.compile(
            rf"(?P<source>{_E})(?:与|和)(?P<target>{_E})"
            r"(?:是|属于)?并列(?:关系|概念|地位)?"
        ),
        0.82,
    ),
)

_SPLIT_TARGETS: Final = re.compile(r"[、,，]|(?:以及|和|与|及)")


def _clean_endpoint(text: str) -> str:
    """清理端点名称；明显是句子片段的返回空串，由调用方丢弃。"""
    cleaned = norm.normalize_display_name(text.strip(_ENDPOINT_TRIM))
    cleaned = _TRAILING_GLUE.sub("", cleaned)
    cleaned = _LEADING_VERBS.sub("", cleaned)
    cleaned = cleaned.strip(_ENDPOINT_TRIM)
    if len(cleaned) > _MAX_ENDPOINT_LENGTH:
        return ""
    if any(marker in cleaned for marker in _BAD_INFIX):
        return ""
    return cleaned


def _iter_targets(text: str) -> list[str]:
    parts = [part for part in _SPLIT_TARGETS.split(text) if part and part.strip()]
    return [_clean_endpoint(part) for part in parts]


def extract_relation_candidates(
    chunk: DocumentChunk,
    *,
    extractor: str = RULE_EXTRACTOR,
    extractor_version: str = RULE_EXTRACTOR_VERSION,
) -> tuple[list[RelationCandidate], list[str]]:
    """抽取单个文档块的关系候选，返回候选与告警。"""
    warnings: list[str] = []
    content = chunk.content or ""
    if not content.strip():
        return [], [f"empty chunk content: {chunk.chunk_id}"]

    source_reference = SourceReference.from_chunk(chunk)
    provenance = ExtractionProvenance(
        extractor=extractor, extractor_version=extractor_version
    )
    collected: dict[tuple[str, RelationType, str], RelationCandidate] = {}

    for sentence in split_sentences(normalize_spacing(content)):
        for definition in _PATTERNS:
            for match in definition.pattern.finditer(sentence):
                groups = match.groupdict()
                source_name = _clean_endpoint(groups.get("source") or "")
                if definition.multi_target:
                    target_names = _iter_targets(groups.get("targets") or "")
                else:
                    target_names = [_clean_endpoint(groups.get("target") or "")]

                if not norm.is_valid_term(source_name):
                    warnings.append(
                        f"dropped relation with invalid source: {chunk.chunk_id}"
                    )
                    continue
                evidence = sentence.strip()[:_MAX_EVIDENCE] or None
                for target_name in target_names:
                    if not norm.is_valid_term(target_name):
                        warnings.append(
                            f"dropped relation with invalid target: {chunk.chunk_id}"
                        )
                        continue
                    if norm.name_key(source_name) == norm.name_key(target_name):
                        warnings.append(f"dropped self relation: {chunk.chunk_id}")
                        continue
                    key = (
                        norm.name_key(source_name),
                        definition.relation_type,
                        norm.name_key(target_name),
                    )
                    candidate = RelationCandidate(
                        source_name=source_name,
                        target_name=target_name,
                        relation_type=definition.relation_type,
                        confidence=min(0.95, round(definition.weight, 3)),
                        evidence_text=evidence,
                        source_references=(source_reference,),
                        extraction=provenance,
                    )
                    existing = collected.get(key)
                    if existing is None or candidate.confidence > existing.confidence:
                        collected[key] = candidate

    candidates = sorted(
        collected.values(),
        key=lambda item: (-item.confidence, item.source_name, item.target_name),
    )
    return candidates, warnings
