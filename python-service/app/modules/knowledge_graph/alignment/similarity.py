"""实体对齐的相似度与理由。

相似度只用于产生“合并候选”，不直接决定事实：达到合并阈值的候选由工作流合并
并保留全部来源与别名，低于阈值的成对候选进入待人工判断清单。跨课程的同名术语
始终不合并，只记录被阻断的原因。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from app.modules.knowledge_graph.entities import normalization as norm
from app.modules.knowledge_graph.schemas import AlignmentReason, PointCandidate

_NAME_WEIGHT: Final = 0.80
_DESCRIPTION_WEIGHT: Final = 0.20
_SECTION_BONUS: Final = 0.03
_SOURCE_BONUS: Final = 0.02
_NAME_SIMILARITY_FLOOR: Final = 0.60
_DESCRIPTION_FLOOR: Final = 0.50


@dataclass(frozen=True, slots=True)
class PairScore:
    """一对候选的相似度、理由与是否因跨课程被阻断。"""

    similarity: float
    reasons: tuple[AlignmentReason, ...] = ()
    cross_course: bool = False


def containment_similarity(left: str, right: str) -> float:
    """一个名称包含另一个时给出偏高但不到 1 的分数，供人工复核。

    纯拉丁缩写不参与包含判定：HTTP/HTTPS、TCP/UDP 这类前缀相同的写法是不同
    概念，按词元 Dice 比较（通常为 0）而不是当作包含关系。
    """
    left_key, right_key = norm.name_key(left), norm.name_key(right)
    if not left_key or not right_key:
        return 0.0
    if not (norm.contains_cjk(left_key) or norm.contains_cjk(right_key)):
        return 0.0
    if left_key in right_key or right_key in left_key:
        shorter, longer = sorted((left_key, right_key), key=len)
        return round(0.60 + 0.40 * len(shorter) / len(longer), 4)
    return 0.0


def name_similarity(left: str, right: str) -> float:
    """名称相似度：完全相同 > 包含关系 > 二元组 Dice。"""
    if norm.name_key(left) == norm.name_key(right):
        return 1.0
    return max(norm.dice_similarity(left, right), containment_similarity(left, right))


def _alias_keys(candidate: PointCandidate) -> set[str]:
    own_key = norm.name_key(candidate.name)
    return {norm.name_key(alias) for alias in candidate.aliases} - {own_key}


def score_pair(left: PointCandidate, right: PointCandidate) -> PairScore:
    """计算两个候选的对齐分数；跨课程直接返回阻断结果。"""
    if left.course_id != right.course_id:
        return PairScore(0.0, (), cross_course=True)

    left_key, right_key = norm.name_key(left.name), norm.name_key(right.name)
    if left_key == right_key:
        return PairScore(1.0, (AlignmentReason.EXACT_NAME,))

    left_aliases, right_aliases = _alias_keys(left), _alias_keys(right)
    if (
        left_key in right_aliases
        or right_key in left_aliases
        or left_aliases & right_aliases
    ):
        return PairScore(0.93, (AlignmentReason.ALIAS_MATCH,))

    reasons: list[AlignmentReason] = []
    name_score = name_similarity(left.name, right.name)
    if name_score >= _NAME_SIMILARITY_FLOOR:
        reasons.append(AlignmentReason.NAME_SIMILARITY)

    description_score = 0.0
    if left.description and right.description:
        description_score = norm.dice_similarity(left.description, right.description)
        if description_score >= _DESCRIPTION_FLOOR:
            reasons.append(AlignmentReason.DESCRIPTION_SIMILARITY)

    bonus = 0.0
    if left.section_path and left.section_path == right.section_path:
        bonus += _SECTION_BONUS
        reasons.append(AlignmentReason.SAME_SECTION)
    left_chunks = {reference.chunk_id for reference in left.source_references}
    right_chunks = {reference.chunk_id for reference in right.source_references}
    if left_chunks & right_chunks:
        bonus += _SOURCE_BONUS
        reasons.append(AlignmentReason.SHARED_SOURCE)

    similarity = (
        _NAME_WEIGHT * name_score + _DESCRIPTION_WEIGHT * description_score + bonus
    )
    return PairScore(min(1.0, round(similarity, 4)), tuple(reasons))
