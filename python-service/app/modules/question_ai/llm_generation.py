"""通过平台模型网关生成题目草稿，可替换 MockQuestionGenerator。

与 Mock 实现同一个可调用协议（GenerationRequest -> QuestionDraft），因此
QuestionAIService 的校验、查重与状态判定都不需要改动。

边界：
- 提示词只放本次请求携带的授权快照（要求、知识点、证据内容），不读库；
- 模型只写题干、选项、答案、解析、分值与难度；草稿 ID、知识点、证据、
  生成元数据由 C 填写，模型无法伪造；
- 输出必须是 JSON，解析或结构校验失败时有限重试，仍失败抛模型不可用；
- 正式出题失败时不回退 Mock，由调用方提示教师 GENERATION_FAILED_MESSAGE；
  Mock 只用于测试与明确标注的演示（2026-12-15 负责人确认）；
- 超时由平台网关负责，重试只针对可重试错误；
- 与 Mock 一致：一次只生成一条草稿；批量由 `QuestionAIService.generate_many()` 循环调用。
"""

import asyncio
import json
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from pydantic import ValidationError as SchemaError

from app.core.exceptions import ModelUnavailableError, RateLimitError
from app.modules.question_ai.schemas import (
    DifficultyLevel,
    GenerationRequest,
    GeneratorMeta,
    QuestionDraft,
    QuestionOption,
    QuestionType,
)
from app.platform.model_gateway import ChatMessage, ChatResult, ModelGateway

# 正式出题失败时给教师看的提示。C 只抛 ModelUnavailableError，由调用方展示这句；
# 不允许用 Mock 草稿冒充"按本次要求生成"的结果（2026-12-15 负责人确认）。
GENERATION_FAILED_MESSAGE = "本次出题失败，请重试或手动出题"

# 模型只允许决定这几个字段；其余字段由 C 赋值。
_ALLOWED_KEYS = (
    "stem",
    "standardAnswer",
    "explanation",
    "score",
    "difficulty",
    "difficultyCoefficient",
    "options",
)

# 单条证据放进提示词的最大字数，避免长讲义撑爆上下文。
_EVIDENCE_LIMIT = 600

_PREFIXES: dict[QuestionType, str] = {
    QuestionType.SINGLE_CHOICE: "sc",
    QuestionType.MULTIPLE_CHOICE: "mc",
    QuestionType.TRUE_FALSE: "tf",
    QuestionType.FILL_BLANK: "fb",
    QuestionType.SHORT_ANSWER: "sa",
}

_SYSTEM_PROMPT = (
    "你是命题助手。根据给出的知识点和证据，出一道题。\n"
    "只返回一个 JSON 对象，不要任何解释或 Markdown。字段：\n"
    'stem（题干）、standardAnswer（答案，按题型：单选题 {"choice":"B"}，'
    '多选题 {"choices":["A","B"]}，判断题 {"value":true}，填空题 {"blanks":["栈顶"]}，'
    '简答题 {"referenceText":"..."}）、explanation（解析）、score（分值，数字）、'
    'difficulty（EASY/MEDIUM/HARD）、difficultyCoefficient（0~1 之间的小数）、'
    "options（选项数组，每项 {key,content}，非选择题省略或空数组）。\n"
    "不要编造知识点 ID，不要输出答案以外的内容。"
)


class _InvalidModelOutput(Exception):
    """模型返回的内容不是合法的草稿 JSON。只在模块内部使用。"""


def _run_sync[T](awaitable: Awaitable[T]) -> T:
    """把异步调用桥接到同步入口；事件循环线程内直接调用无法执行。"""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(awaitable)
    close = getattr(awaitable, "close", None)
    if close is not None:
        close()
    raise RuntimeError("配置了模型网关的出题器必须在事件循环外同步调用，或改用 await agenerate()")


def build_messages(request: GenerationRequest) -> list[ChatMessage]:
    """把本次请求的授权快照整理成消息。不含任何未授权的数据。"""
    knowledge = "\n".join(
        f"- {point.name}（kpId={point.kp_id}，状态 {point.status.value}）"
        for point in request.knowledge_points
    ) or "（未提供）"
    evidence = "\n".join(
        f"[{index}] {item.content[:_EVIDENCE_LIMIT]}"
        for index, item in enumerate(request.source_evidence, start=1)
    ) or "（未提供）"
    user = (
        f"课程：{request.course_id}\n"
        f"题型：{request.question_type.value}\n"
        f"教师要求：{request.requirement}\n"
        f"知识点：\n{knowledge}\n"
        f"证据：\n{evidence}\n"
        "只返回 JSON。"
    )
    return [
        ChatMessage(role="system", content=_SYSTEM_PROMPT),
        ChatMessage(role="user", content=user),
    ]


def _strip_fence(text: str) -> str:
    """模型偶尔会用 ```json 包住输出，这里剥掉围栏。"""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.removeprefix("```").removesuffix("```").strip()
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    return cleaned


class LLMQuestionGenerator:
    """调用模型网关生成草稿。失败时受限于重试次数，不会无限重试。"""

    def __init__(
        self,
        gateway: ModelGateway,
        *,
        max_attempts: int = 2,
        prompt_version: str = "question-draft-v1",
        now: Callable[[], datetime] | None = None,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        self._gateway = gateway
        self._max_attempts = max_attempts
        self._prompt_version = prompt_version
        self._now = now or (lambda: datetime.now(UTC))

    async def agenerate(self, request: GenerationRequest) -> QuestionDraft:
        """异步入口，供事件循环内的调用方使用。"""
        messages = build_messages(request)
        last_error: Exception | None = None
        for _ in range(self._max_attempts):
            started = time.perf_counter()
            try:
                result = await self._gateway.chat(messages)
            except RateLimitError as error:
                last_error = error
                continue
            except ModelUnavailableError as error:
                last_error = error
                continue
            try:
                return self._parse(request, result, started)
            except _InvalidModelOutput as error:
                last_error = error
                continue
        if isinstance(last_error, RateLimitError):
            raise last_error
        raise ModelUnavailableError() from None

    def __call__(self, request: GenerationRequest) -> QuestionDraft:
        """同步入口，与 MockQuestionGenerator 的可调用协议一致。"""
        return _run_sync(self.agenerate(request))

    def _parse(self, request: GenerationRequest, result: ChatResult, started: float) -> QuestionDraft:
        created = self._now()
        try:
            payload = json.loads(_strip_fence(result.text))
        except json.JSONDecodeError as error:
            raise _InvalidModelOutput() from error
        if not isinstance(payload, dict):
            raise _InvalidModelOutput()

        values = {key: payload[key] for key in _ALLOWED_KEYS if key in payload}
        # 缺关键字段时直接视为输出不合法，由上层重试或报模型不可用。
        for required in ("stem", "standardAnswer", "explanation", "score"):
            if required not in values:
                raise _InvalidModelOutput()

        try:
            options = [
                QuestionOption.model_validate(item)
                for item in values.get("options", []) or []
            ]
            difficulty = DifficultyLevel(values.get("difficulty", DifficultyLevel.MEDIUM))
            return QuestionDraft(
                draft_id=f"draft-{created:%Y%m%d}-{_PREFIXES[request.question_type]}",
                question_type=request.question_type,
                stem=values["stem"],
                standard_answer=values["standardAnswer"],
                explanation=values["explanation"],
                score=values["score"],
                difficulty=difficulty,
                difficulty_coefficient=values.get("difficultyCoefficient", 0.5),
                options=options,
                # 知识点、证据与模型输出无关，一律用请求里的授权快照。
                knowledge_points=list(request.knowledge_points),
                source_evidence=list(request.source_evidence),
                generator_meta=GeneratorMeta(
                    generator="LLM",
                    model_name=result.model,
                    prompt_version=self._prompt_version,
                    created_at=created,
                    latency_ms=int((time.perf_counter() - started) * 1000),
                ),
            )
        except (SchemaError, ValueError, TypeError) as error:
            raise _InvalidModelOutput() from error
