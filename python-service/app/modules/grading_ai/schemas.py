"""C 模块（AI 阅卷）的评分请求、评分点结果与建议契约。

边界：这里的分数只是"建议分"，不是正式成绩。教师终审由 Java 业务侧完成，
Python 不写成绩表、不发布成绩。
"""

from enum import StrEnum
from typing import Literal, Self

from pydantic import Field, model_validator

from app.contracts.common import Contract, Identifier, UTCTimestamp


class HitLevel(StrEnum):
    """单个评分点的达成情况。UNJUDGED 表示该评分点无法自动判定。"""

    FULL = "FULL"
    PARTIAL = "PARTIAL"
    MISS = "MISS"
    UNJUDGED = "UNJUDGED"


class RubricItem(Contract):
    """一个评分点。

    keywords 用于确定性匹配；没有关键词时无法自动判定。
    match_mode 区分两种语义：
      ANY —— keywords 是同义表达，命中任意一个即算达成（如“后进先出”/“LIFO”）；
      ALL —— keywords 是并列要点，全部命中才算达成（如要求举两个例子）。
    """

    item_id: Identifier
    description: str
    max_score: float = Field(gt=0.0)
    keywords: list[Identifier] = Field(default_factory=list)
    match_mode: Literal["ANY", "ALL"] = "ALL"


class GradingRequest(Contract):
    """主观题评分请求。学生作答属于敏感数据，日志与异常中不得输出原文。"""

    submission_id: Identifier
    question_id: Identifier
    course_id: Identifier
    student_answer: str
    rubric: list[RubricItem]
    max_score: float = Field(gt=0.0)
    reference_answer: str | None = None

    @model_validator(mode="after")
    def rubric_within_max_score(self) -> Self:
        if not self.rubric:
            raise ValueError("评分请求至少需要一个评分点")
        total = sum(item.max_score for item in self.rubric)
        # 允许浮点误差，但评分点总分不得超过题目满分
        if total > self.max_score + 1e-6:
            raise ValueError(f"评分点总分 {total} 超过题目满分 {self.max_score}")
        return self


class CriterionResult(Contract):
    """一个评分点的判定结果，附命中与缺失的关键词，便于教师复核。"""

    item_id: Identifier
    description: str
    hit: HitLevel
    score: float = Field(ge=0.0)
    max_score: float = Field(gt=0.0)
    matched_keywords: list[str] = Field(default_factory=list)
    missing_keywords: list[str] = Field(default_factory=list)
    reason: str = ""


class SubjectiveGradingSuggestion(Contract):
    """对外输出的评分建议。只是建议，必须经教师确认后才能成为成绩。"""

    suggestion_id: Identifier
    submission_id: Identifier
    question_id: Identifier
    suggested_score: float = Field(ge=0.0)
    max_score: float = Field(gt=0.0)
    confidence: float = Field(ge=0.0, le=1.0)
    needs_human_review: bool = False
    review_reasons: list[str] = Field(default_factory=list)
    criterion_results: list[CriterionResult]
    feedback: str
    created_at: UTCTimestamp
