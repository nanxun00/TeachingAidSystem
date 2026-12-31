"""Offline tests for the A-module material parsing service."""

import asyncio
import json
from collections.abc import Sequence

import pytest

from app.core.config import Settings
from app.core.exceptions import ModelUnavailableError, RateLimitError
from app.modules.knowledge_engine.document.material import (
    ABSOLUTE_CONTENT_CHAR_LIMIT,
    MaterialContentEmptyError,
    MaterialContentTooLongError,
    MaterialNotTeachingContentError,
    MaterialParsingService,
    LLMMaterialParser,
    OMISSION_NOTICE,
    prepare_material_excerpt,
)
from app.platform.model_gateway import ChatMessage, ModelGateway
from app.schemas.ai_contracts import MaterialRequest


def anyio_backend() -> str:
    return "asyncio"


class ScriptedProvider:
    def __init__(self, responses: Sequence[str | Exception]) -> None:
        self._responses = list(responses)
        self.calls: list[tuple[ChatMessage, ...]] = []

    async def chat(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str,
    ) -> str:
        self.calls.append(tuple(messages))
        response = self._responses[
            min(len(self.calls) - 1, len(self._responses) - 1)
        ]
        if isinstance(response, Exception):
            raise response
        return response

    async def embed(
        self,
        texts: Sequence[str],
        *,
        model: str,
    ) -> list[list[float]]:
        raise NotImplementedError


class HangingProvider:
    def __init__(self) -> None:
        self.calls = 0

    async def chat(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str,
    ) -> str:
        self.calls += 1
        await asyncio.sleep(1)
        raise AssertionError("timeout should cancel the provider call")

    async def embed(
        self,
        texts: Sequence[str],
        *,
        model: str,
    ) -> list[list[float]]:
        raise NotImplementedError


def _reply(**overrides: object) -> str:
    payload: dict[str, object] = {
        "applicable": True,
        "title": "栈",
        "category": "数据结构",
        "summary": "栈采用后进先出访问原则。",
        "keyPoints": ["栈", "后进先出"],
    }
    payload.update(overrides)
    return json.dumps(payload, ensure_ascii=False)


def _service(
    responses: Sequence[str | Exception],
) -> tuple[MaterialParsingService, ScriptedProvider]:
    provider = ScriptedProvider(responses)
    gateway = ModelGateway(provider, Settings())
    return (
        MaterialParsingService(LLMMaterialParser(gateway, max_attempts=2)),
        provider,
    )


@pytest.mark.anyio
async def test_material_parse_returns_java_contract_fields() -> None:
    service, provider = _service([_reply()])

    response = await service.parse(
        MaterialRequest(content="栈是一种后进先出（LIFO）的线性数据结构。")
    )

    assert response.model_dump(by_alias=True) == {
        "title": "栈",
        "category": "数据结构",
        "summary": "栈采用后进先出访问原则。",
        "keyPoints": ["栈", "后进先出"],
    }
    joined = "\n".join(message.content for message in provider.calls[0])
    assert "后进先出（LIFO）" in joined
    assert "不得补充原文没有的事实" in joined


@pytest.mark.anyio
async def test_multi_paragraph_chinese_keeps_order_in_model_input() -> None:
    service, provider = _service(
        [
            _reply(
                summary="栈采用后进先出，队列采用先进先出。",
                keyPoints=["栈", "后进先出", "队列", "先进先出"],
            )
        ]
    )
    paragraphs = [
        "第一章 数据结构",
        "栈遵循后进先出，入栈和出栈发生在栈顶。",
        "队列遵循先进先出，元素从队尾进入、从队首离开。",
    ]

    response = await service.parse(
        MaterialRequest(content="\n\n".join(paragraphs))
    )

    assert response.key_points == ["栈", "后进先出", "队列", "先进先出"]
    user_content = provider.calls[0][1].content
    positions = [user_content.index(paragraph) for paragraph in paragraphs]
    assert positions == sorted(positions)


@pytest.mark.anyio
async def test_blank_content_is_rejected_before_calling_model() -> None:
    service, provider = _service([_reply()])

    with pytest.raises(MaterialContentEmptyError):
        await service.parse(MaterialRequest(content=" \u200b\t\r\n "))

    assert provider.calls == []


@pytest.mark.anyio
async def test_absolute_content_limit_is_rejected() -> None:
    service, provider = _service([_reply()])

    with pytest.raises(MaterialContentTooLongError):
        await service.parse(
            MaterialRequest(content="课" * (ABSOLUTE_CONTENT_CHAR_LIMIT + 1))
        )

    assert provider.calls == []


def test_long_content_keeps_bounded_excerpt_without_mutating_original() -> None:
    original_paragraphs = [
        "开头甲" * 1_000,
        "中二乙" * 1_000,
        "中三丙" * 1_000,
        "结尾丁" * 1_000,
    ]
    original = "\n\n".join(original_paragraphs)

    excerpt = prepare_material_excerpt(original)

    assert excerpt.truncated is True
    assert len(excerpt.text) <= 12_000
    assert OMISSION_NOTICE in excerpt.text
    assert original_paragraphs[0] in excerpt.text
    assert original_paragraphs[1] in excerpt.text
    assert original_paragraphs[2] not in excerpt.text
    assert original_paragraphs[3] in excerpt.text
    # The caller-owned original remains unchanged and can be preserved by Java.
    assert original.startswith("开头甲")
    assert original.endswith("结尾丁")


@pytest.mark.anyio
async def test_truncation_context_is_explicit_in_model_messages() -> None:
    service, provider = _service([_reply()])
    content = "\n\n".join(
        [
            "开头栈" * 1_000,
            "后进先出" * 1_000,
            "中三丙" * 1_000,
            "结尾丁" * 1_000,
        ]
    )

    await service.parse(MaterialRequest(content=content))

    user_message = provider.calls[0][1].content
    assert "中间内容未提供，禁止推断" in user_message
    assert OMISSION_NOTICE in user_message
    assert "中三丙" not in user_message


@pytest.mark.anyio
async def test_model_failure_is_retried_then_reported() -> None:
    service, provider = _service([ModelUnavailableError(), ModelUnavailableError()])

    with pytest.raises(ModelUnavailableError):
        await service.parse(MaterialRequest(content="栈采用后进先出规则。"))

    assert len(provider.calls) == 2


@pytest.mark.anyio
async def test_model_timeout_is_retried_then_reported() -> None:
    provider = HangingProvider()
    gateway = ModelGateway(
        provider,
        Settings(model_timeout_seconds=0.01),
    )
    service = MaterialParsingService(
        LLMMaterialParser(gateway, max_attempts=2)
    )

    with pytest.raises(ModelUnavailableError):
        await service.parse(MaterialRequest(content="栈采用后进先出规则。"))

    assert provider.calls == 2


@pytest.mark.anyio
async def test_invalid_output_is_retried_before_success() -> None:
    service, provider = _service(["不是 JSON", _reply()])

    response = await service.parse(
        MaterialRequest(content="栈是一种后进先出的数据结构。")
    )

    assert response.key_points == ["栈", "后进先出"]
    assert len(provider.calls) == 2


@pytest.mark.anyio
async def test_ungrounded_key_point_is_not_accepted() -> None:
    service, provider = _service(
        [_reply(keyPoints=["栈", "队列"])]
    )

    with pytest.raises(ModelUnavailableError):
        await service.parse(MaterialRequest(content="栈采用后进先出规则。"))

    assert len(provider.calls) == 2


@pytest.mark.anyio
async def test_non_teaching_content_has_explicit_error() -> None:
    service, provider = _service(
        [
            json.dumps(
                {"applicable": False, "reason": "没有教学内容"},
                ensure_ascii=False,
            )
        ]
    )

    with pytest.raises(MaterialNotTeachingContentError):
        await service.parse(MaterialRequest(content="明天午饭吃什么"))

    assert len(provider.calls) == 1


@pytest.mark.anyio
async def test_rate_limit_remains_retryable_error() -> None:
    service, provider = _service([RateLimitError(), RateLimitError()])

    with pytest.raises(RateLimitError):
        await service.parse(MaterialRequest(content="栈采用后进先出规则。"))

    assert len(provider.calls) == 2
