"""GradingAIService：主观题评分建议。

流程：确定性评分点判定 -> 汇总建议分与置信度 -> 生成评语 -> 标注是否需人工复核。
模型只负责把结构化结果写成评语，不能改分数；教师终审由 Java 业务侧完成。
"""

from collections.abc import Callable
from datetime import UTC, datetime

from app.modules.grading_ai.rubric import score_all
from app.modules.grading_ai.schemas import (
    CriterionResult,
    GradingRequest,
    HitLevel,
    SubjectiveGradingSuggestion,
)

# 模型接入点：入参是已判定好的评分点结果，出参只能是评语文本。
type FeedbackWriter = Callable[[GradingRequest, list[CriterionResult]], str]

# 低于该置信度时提示教师重点复核，阈值集中在这里方便后续调参。
_CONFIDENCE_REVIEW_THRESHOLD = 0.6
# 归一化后少于该长度的作答视为过短，需要人工确认。
_MIN_ANSWER_LENGTH = 4


class GradingAIService:
    """对外只暴露 suggest：给一份作答，出一份建议。"""

    def __init__(
        self,
        feedback_writer: FeedbackWriter | None = None,
        *,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._feedback_writer = feedback_writer
        self._now = now or (lambda: datetime.now(UTC))

    def suggest(self, request: GradingRequest) -> SubjectiveGradingSuggestion:
        results = score_all(request.rubric, request.student_answer)
        suggested = min(request.max_score, round(sum(item.score for item in results), 2))
        confidence = self._confidence(request, results)
        reasons = self._review_reasons(request, results, confidence)

        return SubjectiveGradingSuggestion(
            suggestion_id=f"sg-{request.submission_id}",
            submission_id=request.submission_id,
            question_id=request.question_id,
            suggested_score=suggested,
            max_score=request.max_score,
            confidence=confidence,
            needs_human_review=bool(reasons),
            review_reasons=reasons,
            criterion_results=results,
            feedback=self._write_feedback(request, results),
            created_at=self._now(),
        )

    def _confidence(self, request: GradingRequest, results: list[CriterionResult]) -> float:
        """置信度只反映"这次判定有多可靠"，不代表学生答得好不好。"""
        if not request.student_answer.strip():
            return 0.0

        judged = [item for item in results if item.hit is not HitLevel.UNJUDGED]
        judged_ratio = len(judged) / len(results) if results else 0.0

        keywords = [word for item in request.rubric for word in item.keywords]
        if keywords:
            matched = sum(len(item.matched_keywords) for item in results)
            keyword_ratio = min(1.0, matched / len(keywords))
        else:
            keyword_ratio = 0.0

        # 全部评分点可判定时，置信度落在 0.6～1.0；有未判定项则按比例下降。
        return round(judged_ratio * (0.6 + 0.4 * keyword_ratio), 3)

    def _review_reasons(
        self,
        request: GradingRequest,
        results: list[CriterionResult],
        confidence: float,
    ) -> list[str]:
        reasons: list[str] = []

        if not request.student_answer.strip():
            reasons.append("学生答案为空，无法给出建议分")

        unjudged = [item.description for item in results if item.hit is HitLevel.UNJUDGED]
        if unjudged:
            reasons.append("以下评分点无法自动判定：" + "、".join(unjudged))

        compact = "".join(request.student_answer.split())
        if compact and len(compact) < _MIN_ANSWER_LENGTH:
            reasons.append("作答过短，可能无法体现真实水平")

        if confidence < _CONFIDENCE_REVIEW_THRESHOLD:
            reasons.append(f"判定置信度偏低（{confidence:.2f}），建议教师重点复核")

        return reasons

    def _write_feedback(
        self,
        request: GradingRequest,
        results: list[CriterionResult],
    ) -> str:
        """优先用注入的模型写手；没有则用确定性模板，保证离线可运行。"""
        if self._feedback_writer is not None:
            return self._feedback_writer(request, results)
        return default_feedback(request, results)


def default_feedback(request: GradingRequest, results: list[CriterionResult]) -> str:
    """确定性评语模板。模型写手失败时也回退到它，保证离线可用。"""
    full = [item for item in results if item.hit is HitLevel.FULL]
    missed = [item for item in results if item.hit is HitLevel.MISS]
    total_score = round(sum(item.score for item in results), 2)

    parts = [
        f"共 {len(results)} 个评分点，完整达成 {len(full)} 个，"
        f"建议得分 {total_score:g} / {request.max_score:g}。"
    ]
    if missed:
        parts.append("未覆盖的评分点：" + "；".join(item.description for item in missed) + "。")
    if full:
        parts.append("已达成：" + "；".join(item.description for item in full) + "。")
    parts.append("以上为系统建议，最终得分以教师评定为准。")
    return "".join(parts)
