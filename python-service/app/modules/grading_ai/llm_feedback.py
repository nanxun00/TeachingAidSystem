"""用平台模型网关写主观题评语；失败则回退到确定性模板。

与 service 的 feedback_writer 注入点相同签名，因此 GradingAIService 无需改动。
提示词只带评分点判定结果（描述、命中、缺失关键词、得分），不带学生作答原文。
"""

import asyncio
from collections.abc import Awaitable, Callable

from app.core.exceptions import ModelUnavailableError, RateLimitError
from app.modules.grading_ai.schemas import CriterionResult, GradingRequest
from app.modules.grading_ai.service import default_feedback
from app.platform.model_gateway import ChatMessage, ModelGateway

# 评语字数上限，超过说明模型没按要求输出，按失败处理。
_MAX_CHARS = 300

_SYSTEM_PROMPT = (
    "你是阅卷助手。根据评分点判定结果，写一段给学生的简短评语（中文，300 字以内）。"
    "不要重述分数计算过程，不要编造学生没写过的内容。只返回评语文本，不要 Markdown。"
)


def _run_sync[T](awaitable: Awaitable[T]) -> T:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(awaitable)
    close = getattr(awaitable, "close", None)
    if close is not None:
        close()
    raise RuntimeError("配置了模型网关的评语写手必须在事件循环外同步调用，或改用 await awrite()")


def build_messages(request: GradingRequest, results: list[CriterionResult]) -> list[ChatMessage]:
    """把判定结果整理成消息；学生作答原文不进入提示词。"""
    lines = []
    for item in results:
        lines.append(
            f"- {item.description}：{item.hit.value}，得分 {item.score:g}/{item.max_score:g}"
            + (
                f"，命中的关键词：{'、'.join(item.matched_keywords)}"
                if item.matched_keywords
                else ""
            )
            + (
                f"，未覆盖：{'、'.join(item.missing_keywords)}"
                if item.missing_keywords
                else ""
            )
        )
    total = round(sum(item.score for item in results), 2)
    user = (
        f"满分 {request.max_score:g}，建议得分 {total:g}。\n"
        f"评分点结果：\n" + "\n".join(lines)
    )
    return [
        ChatMessage(role="system", content=_SYSTEM_PROMPT),
        ChatMessage(role="user", content=user),
    ]


class LLMFeedbackWriter:
    """调用模型网关生成评语；失败时回退，不影响建议分本身。"""

    def __init__(
        self,
        gateway: ModelGateway,
        *,
        max_attempts: int = 2,
        fallback: Callable[[GradingRequest, list[CriterionResult]], str] | None = None,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        self._gateway = gateway
        self._max_attempts = max_attempts
        self._fallback = fallback or default_feedback

    async def awrite(self, request: GradingRequest, results: list[CriterionResult]) -> str:
        messages = build_messages(request, results)
        for _ in range(self._max_attempts):
            try:
                result = await self._gateway.chat(messages)
            except RateLimitError:
                continue
            except ModelUnavailableError:
                continue
            text = result.text.strip()
            # 空回复或明显超长的回复都视为模型输出不合格，继续重试。
            if text and len(text) <= _MAX_CHARS:
                return text
        return self._fallback(request, results)

    def __call__(self, request: GradingRequest, results: list[CriterionResult]) -> str:
        return _run_sync(self.awrite(request, results))
