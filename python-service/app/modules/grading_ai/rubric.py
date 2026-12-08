"""按评分点做确定性评分，不调用模型。

做法：把评分点的关键词在学生作答里做包含匹配，按命中比例给分。
关键词命中不等于语义正确，所以这里只产出"建议分 + 依据"，最终由教师确认。
"""

import unicodedata

from app.modules.grading_ai.schemas import CriterionResult, HitLevel, RubricItem


def normalize(text: str) -> str:
    """去掉空白与标点并转小写，避免全角半角和多余空格造成漏判。"""
    return "".join(
        char for char in text
        if not char.isspace() and not unicodedata.category(char).startswith("P")
    ).lower()


def _round_half(score: float) -> float:
    """分数取到 0.5 的整数倍，避免出现 3.3333 这类难以复核的小数。"""
    return round(score * 2) / 2


def score_item(item: RubricItem, student_answer: str) -> CriterionResult:
    """按关键词覆盖情况判定单个评分点。"""
    if not item.keywords:
        # 没有关键词就无法自动判定，必须交回教师，不能默认给分或默认扣分。
        return CriterionResult(
            item_id=item.item_id,
            description=item.description,
            hit=HitLevel.UNJUDGED,
            score=0.0,
            max_score=item.max_score,
            reason="该评分点未配置关键词，需教师人工判定",
        )

    answer = normalize(student_answer)
    matched = [word for word in item.keywords if normalize(word) in answer]
    missing = [word for word in item.keywords if word not in matched]
    ratio = len(matched) / len(item.keywords)

    # ANY：同义词命中一个即可；ALL：并列要点需全部命中。
    if item.match_mode == "ANY":
        ratio = 1.0 if matched else 0.0

    if ratio >= 1.0:
        hit = HitLevel.FULL
        score = item.max_score
        reason = ("命中评分点的同义表达" if item.match_mode == "ANY"
                  else "评分点要求的关键词全部命中")
    elif ratio > 0.0:
        hit = HitLevel.PARTIAL
        score = _round_half(item.max_score * ratio)
        reason = f"命中 {len(matched)}/{len(item.keywords)} 个关键词，按比例给分"
    else:
        hit = HitLevel.MISS
        score = 0.0
        reason = "未命中该评分点的任何关键词"

    return CriterionResult(
        item_id=item.item_id,
        description=item.description,
        hit=hit,
        score=score,
        max_score=item.max_score,
        matched_keywords=matched,
        missing_keywords=missing,
        reason=reason,
    )


def score_all(rubric: list[RubricItem], student_answer: str) -> list[CriterionResult]:
    """逐个评分点判定，保持与请求相同的顺序。"""
    return [score_item(item, student_answer) for item in rubric]
