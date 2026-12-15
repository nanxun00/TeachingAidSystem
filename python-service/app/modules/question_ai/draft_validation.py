"""按题型校验 QuestionDraft 的结构与答案。

校验全部是确定性规则，不调用模型。模型只能生成草稿，不能自证答案正确。
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from app.modules.question_ai.schemas import (
    KnowledgePointStatus,
    QualitySeverity,
    QuestionDraft,
    QuestionType,
)

type IssueCode = Literal[
    "STEM_TOO_SHORT",
    "OPTION_COUNT",
    "OPTION_KEY_INVALID",
    "OPTION_CONTENT_EMPTY",
    "ANSWER_SHAPE",
    "ANSWER_NOT_IN_OPTIONS",
    "EXPLANATION_MISSING",
    "KNOWLEDGE_POINT_MISSING",
    "KNOWLEDGE_POINT_UNCONFIRMED",
    "EVIDENCE_MISSING",
]

# 每种题型要求的答案键。形状不对时直接报 ANSWER_SHAPE，不去猜。
ANSWER_KEY_BY_TYPE: dict[QuestionType, str] = {
    QuestionType.SINGLE_CHOICE: "choice",
    QuestionType.MULTIPLE_CHOICE: "choices",
    QuestionType.TRUE_FALSE: "value",
    QuestionType.FILL_BLANK: "blanks",
    QuestionType.SHORT_ANSWER: "referenceText",
}

_CHOICE_TYPES = frozenset({QuestionType.SINGLE_CHOICE, QuestionType.MULTIPLE_CHOICE})


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """code 供测试断言，message 直接给审核员看。"""

    code: IssueCode
    severity: QualitySeverity
    message: str


@dataclass(frozen=True, slots=True)
class DraftValidation:
    """收集全部问题，让审核员一次看全，而不是改一处报一处。"""

    issues: tuple[ValidationIssue, ...]

    @property
    def can_submit(self) -> bool:
        return not any(issue.severity is QualitySeverity.ERROR for issue in self.issues)


def validate_draft(draft: QuestionDraft) -> DraftValidation:
    """按题型检查题干、选项、答案、解析、标签与来源。"""
    issues: list[ValidationIssue] = []

    def error(code: IssueCode, message: str) -> None:
        issues.append(ValidationIssue(code, QualitySeverity.ERROR, message))

    def warn(code: IssueCode, message: str) -> None:
        issues.append(ValidationIssue(code, QualitySeverity.WARNING, message))

    if len(draft.stem.strip()) < 8:
        error("STEM_TOO_SHORT", "题干为空或过短，无法构成有效试题")

    option_keys = [option.key for option in draft.options]
    if draft.question_type in _CHOICE_TYPES:
        if len(draft.options) < 2:
            error("OPTION_COUNT", f"选择题至少需要 2 个选项，当前 {len(draft.options)} 个")
        if len(set(option_keys)) != len(option_keys):
            error("OPTION_KEY_INVALID", "选项标号重复")
        if any(not option.content.strip() for option in draft.options):
            error("OPTION_CONTENT_EMPTY", "存在内容为空的选项")

    expected_key = ANSWER_KEY_BY_TYPE[draft.question_type]
    answer = draft.standard_answer.get(expected_key)
    if expected_key not in draft.standard_answer:
        error("ANSWER_SHAPE", f"{draft.question_type} 的答案必须包含字段 {expected_key}")
    else:
        _check_answer_shape(draft.question_type, answer, option_keys, error)

    if not draft.explanation.strip():
        error("EXPLANATION_MISSING", "缺少答案解析，教师无法快速复核")

    if not draft.knowledge_points:
        error("KNOWLEDGE_POINT_MISSING", "未关联任何知识点")
    else:
        unconfirmed = [
            tag.name
            for tag in draft.knowledge_points
            if tag.status is not KnowledgePointStatus.CONFIRMED
        ]
        if unconfirmed:
            warn("KNOWLEDGE_POINT_UNCONFIRMED", f"以下知识点未确认，仅作候选标签：{unconfirmed}")

    if not draft.source_evidence:
        error("EVIDENCE_MISSING", "缺少课程证据，无法追溯到教材原文")

    return DraftValidation(tuple(issues))


def _check_answer_shape(
    question_type: QuestionType,
    answer: object,
    option_keys: list[str],
    error: Callable[[IssueCode, str], None],
) -> None:
    """答案必须落在选项范围内，且类型与题型匹配。"""
    match question_type:
        case QuestionType.SINGLE_CHOICE:
            if not isinstance(answer, str) or answer not in option_keys:
                error("ANSWER_NOT_IN_OPTIONS", f"单选题答案 {answer!r} 不在选项范围内")
        case QuestionType.MULTIPLE_CHOICE:
            if not isinstance(answer, list) or not answer:
                error("ANSWER_SHAPE", "多选题答案必须是非空选项列表")
            elif len(set(answer)) != len(answer):
                error("ANSWER_SHAPE", "多选题答案存在重复选项")
            elif any(item not in option_keys for item in answer):
                error("ANSWER_NOT_IN_OPTIONS", "多选题答案含选项范围外的标号")
        case QuestionType.TRUE_FALSE:
            if not isinstance(answer, bool):
                error("ANSWER_SHAPE", "判断题答案必须是布尔值")
        case QuestionType.FILL_BLANK:
            if not isinstance(answer, list) or not answer:
                error("ANSWER_SHAPE", "填空题答案必须是非空列表")
            elif any(not isinstance(item, str) or not item.strip() for item in answer):
                error("ANSWER_SHAPE", "填空题答案存在空值")
        case QuestionType.SHORT_ANSWER:
            if not isinstance(answer, str) or not answer.strip():
                error("ANSWER_SHAPE", "主观题必须给出参考答案文本")
