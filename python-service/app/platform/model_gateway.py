"""供领域 Service 注入的最小模型网关。具体供应商适配器等待联调。"""

import asyncio
from collections.abc import Awaitable, Sequence
from typing import Annotated, Literal, Protocol

from pydantic import Field, FiniteFloat, ValidationError as SchemaError

from app.contracts.common import Contract
from app.core.config import Settings
from app.core.exceptions import ModelUnavailableError, RateLimitError, ValidationError

type Text = Annotated[str, Field(min_length=1, pattern=r"\S")]
type Vector = Annotated[list[FiniteFloat], Field(min_length=1)]


class ChatMessage(Contract, frozen=True):
    role: Literal["system", "user", "assistant"]
    content: Text


class ChatResult(Contract):
    text: Text
    model: Text


class EmbeddingResult(Contract):
    vectors: list[Vector]
    model: Text


class ModelProvider(Protocol):
    """适配器返回文本或原始向量，显式限流使用 RateLimitError。"""

    async def chat(self, messages: Sequence[ChatMessage], *, model: str) -> str: ...

    async def embed(self, texts: Sequence[str], *, model: str) -> list[list[float]]: ...


class ModelGateway:
    def __init__(self, provider: ModelProvider, settings: Settings) -> None:
        self.provider = provider
        self.settings = settings

    async def _call[T](self, operation: Awaitable[T]) -> T:
        try:
            async with asyncio.timeout(self.settings.model_timeout_seconds):
                return await operation
        except RateLimitError:
            raise
        except Exception:
            # 供应商异常可能包含 prompt、凭据或原始响应。调用方仅获取公共错误。
            raise ModelUnavailableError() from None

    async def chat(self, messages: Sequence[ChatMessage]) -> ChatResult:
        batch = tuple(messages)
        if not batch or not all(isinstance(message, ChatMessage) for message in batch):
            raise ValidationError("a batch of chat messages is required")
        model = self.settings.chat_model
        text = await self._call(self.provider.chat(batch, model=model))
        try:
            return ChatResult.model_validate({"text": text, "model": model}, strict=True)
        except SchemaError:
            raise ModelUnavailableError() from None

    async def embed(self, texts: Sequence[str]) -> EmbeddingResult:
        batch = tuple(texts)
        if isinstance(texts, str) or not batch or not all(isinstance(t, str) and t.strip() for t in batch):
            raise ValidationError("a batch of nonempty texts is required")
        model = self.settings.embedding_model
        raw = await self._call(self.provider.embed(batch, model=model))
        try:
            result = EmbeddingResult.model_validate({"vectors": raw, "model": model}, strict=True)
        except SchemaError:
            raise ModelUnavailableError() from None
        if len(result.vectors) != len(batch) or len({len(vector) for vector in result.vectors}) != 1:
            raise ModelUnavailableError()
        return result
