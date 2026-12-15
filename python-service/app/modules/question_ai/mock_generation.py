"""离线的 Mock 出题器：为四种客观题型生成可校验的草稿。

真实接入时，这个类会被替换为调用模型网关的实现；QuestionAIService 只依赖
可调用对象，因此替换时无需改动服务、校验和查重逻辑。

本类只用于测试与明确标注的演示，正式出题不要注入它（2026-12-15 负责人确认：
模型调用重试耗尽时报错并提示教师，不回退 Mock 草稿）。
"""

from collections.abc import Callable
from datetime import UTC, datetime

from app.modules.question_ai.schemas import (
    DifficultyLevel,
    GenerationRequest,
    GeneratorMeta,
    QuestionDraft,
    QuestionOption,
    QuestionType,
)

# 每种题型的固定内容。Mock 的意义在于形状正确，而不是内容多有价值。
_STEMS: dict[QuestionType, str] = {
    QuestionType.SINGLE_CHOICE: "下列关于栈（Stack）特性的叙述中，正确的是（　）。",
    QuestionType.MULTIPLE_CHOICE: "下列关于栈的叙述中，正确的有（　）。",
    QuestionType.TRUE_FALSE: "栈遵循后进先出原则，插入和删除都只能在栈顶进行。",
    QuestionType.FILL_BLANK: "栈的插入和删除操作都在同一端进行，这一端称为____。",
}

_OPTIONS: dict[QuestionType, list[QuestionOption]] = {
    QuestionType.SINGLE_CHOICE: [
        QuestionOption(key="A", content="栈允许在两端同时插入和删除"),
        QuestionOption(key="B", content="栈遵循后进先出，插入和删除均在栈顶"),
        QuestionOption(key="C", content="栈遵循先进先出"),
    ],
    QuestionType.MULTIPLE_CHOICE: [
        QuestionOption(key="A", content="插入和删除都在栈顶进行"),
        QuestionOption(key="B", content="遵循后进先出原则"),
        QuestionOption(key="C", content="遵循先进先出原则"),
        QuestionOption(key="D", content="可用顺序存储或链式存储实现"),
    ],
}

_ANSWERS: dict[QuestionType, dict[str, object]] = {
    QuestionType.SINGLE_CHOICE: {"choice": "B"},
    QuestionType.MULTIPLE_CHOICE: {"choices": ["A", "B", "D"]},
    QuestionType.TRUE_FALSE: {"value": True},
    QuestionType.FILL_BLANK: {"blanks": ["栈顶"]},
}

_EXPLANATIONS: dict[QuestionType, str] = {
    QuestionType.SINGLE_CHOICE: "栈只允许在一端插入和删除，遵循后进先出原则。",
    QuestionType.MULTIPLE_CHOICE: "栈的插入和删除都在栈顶，遵循后进先出；存储结构两种皆可。",
    QuestionType.TRUE_FALSE: "栈顶是唯一允许插入和删除的一端，操作顺序为后进先出。",
    QuestionType.FILL_BLANK: "栈顶是插入和删除操作所在的一端，另一端为栈底。",
}

# 题型前缀用于区分草稿标识，避免不同题型生成同一个 ID。
_PREFIXES: dict[QuestionType, str] = {
    QuestionType.SINGLE_CHOICE: "sc",
    QuestionType.MULTIPLE_CHOICE: "mc",
    QuestionType.TRUE_FALSE: "tf",
    QuestionType.FILL_BLANK: "fb",
}


class MockQuestionGenerator:
    """按请求题型返回固定草稿，可注入时钟以便测试结果确定。"""

    def __init__(self, now: Callable[[], datetime] | None = None) -> None:
        self._now = now or (lambda: datetime.now(UTC))

    def __call__(self, request: GenerationRequest) -> QuestionDraft:
        question_type = request.question_type
        if question_type not in _PREFIXES:
            raise ValueError(f"Mock 出题器暂不支持题型 {question_type}")

        created = self._now()
        # draft_id 带日期和题型前缀，便于人工核对；仍由 C 生成，不是 Java 的 question_id。
        draft_id = f"draft-{created:%Y%m%d}-{_PREFIXES[question_type]}"

        return QuestionDraft(
            draft_id=draft_id,
            question_type=question_type,
            stem=_STEMS[question_type],
            standard_answer=dict(_ANSWERS[question_type]),
            explanation=_EXPLANATIONS[question_type],
            score=2.0,
            difficulty=DifficultyLevel.EASY,
            difficulty_coefficient=0.35,
            options=list(_OPTIONS.get(question_type, [])),
            knowledge_points=list(request.knowledge_points),
            source_evidence=list(request.source_evidence),
            generator_meta=GeneratorMeta(
                generator="MOCK",
                model_name="mock-generator",
                prompt_version="mock-v1",
                created_at=created,
            ),
        )
