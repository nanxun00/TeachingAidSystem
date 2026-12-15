"""模型网关评语写手的离线测试。

覆盖正常回复、失败回退、空回复回退、提示词不含作答原文，以及与
GradingAIService 的联用。
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import pytest

from app.core.exceptions import ModelUnavailableError
from app.modules.grading_ai.llm_feedback import LLMFeedbackWriter, build_messages
from app.modules.grading_ai.rubric import score_all
from app.modules.grading_ai.schemas import GradingRequest, RubricItem
from app.modules.grading_ai.service import GradingAIService, default_feedback
from app.platform.model_gateway import ChatMessage, ModelGateway
from app.core.config import Settings

NOW = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)
ANSWER = "栈是后进先出的，插入和删除都只在栈顶进行。"
MODEL_TEXT = "你抓住了栈的后进先出特点；如果能举一个应用场景，答案会更完整。"


def anyio_backend() -> str:
    return "asyncio"


class ScriptedProvider:
    def __init__(self, responses: Sequence[str | Exception]) -> None:
        self._responses = list(responses)
        self.calls: list[tuple[ChatMessage, ...]] = []

    async def chat(self, messages: Sequence[ChatMessage], *, model: str) -> str:
        self.calls.append(tuple(messages))
        response = self._responses[min(len(self.calls) - 1, len(self._responses) - 1)]
        if isinstance(response, Exception):
            raise response
        return response

    async def embed(self, texts: Sequence[str], *, model: str) -> list[list[float]]:
        raise NotImplementedError


def _request() -> GradingRequest:
    return GradingRequest(
        submission_id="sub-001",
        question_id="q-001",
        course_id="course-ds-2024",
        student_answer=ANSWER,
        rubric=[
            RubricItem(item_id="r1", description="说明后进先出", max_score=4.0,
                       keywords=["后进先出", "LIFO"], match_mode="ANY"),
            RubricItem(item_id="r2", description="说明只在栈顶操作", max_score=3.0,
                       keywords=["栈顶"]),
            RubricItem(item_id="r3", description="举出应用场景", max_score=3.0,
                       keywords=["函数调用", "括号匹配"]),
        ],
        max_score=10.0,
    )


def _results(request: GradingRequest):
    return score_all(request.rubric, request.student_answer)


def _gateway(provider) -> ModelGateway:
    return ModelGateway(provider, Settings())


@pytest.mark.anyio
async def test_model_text_is_used_as_feedback() -> None:
    provider = ScriptedProvider([MODEL_TEXT])
    writer = LLMFeedbackWriter(_gateway(provider))
    request = _request()

    text = await writer.awrite(request, _results(request))

    assert text == MODEL_TEXT


def test_prompt_does_not_contain_student_answer() -> None:
    request = _request()

    messages = build_messages(request, _results(request))

    joined = "\n".join(message.content for message in messages)
    assert ANSWER not in joined
    assert "说明后进先出" in joined
    assert request.max_score == 10.0


@pytest.mark.anyio
async def test_model_failure_falls_back_to_template() -> None:
    provider = ScriptedProvider([ModelUnavailableError()])
    writer = LLMFeedbackWriter(_gateway(provider), max_attempts=2)
    request = _request()
    results = _results(request)

    text = await writer.awrite(request, results)

    assert text == default_feedback(request, results)
    assert len(provider.calls) == 2


@pytest.mark.anyio
async def test_empty_reply_falls_back_to_template() -> None:
    provider = ScriptedProvider(["   "])
    writer = LLMFeedbackWriter(_gateway(provider), max_attempts=2)
    request = _request()

    text = await writer.awrite(request, _results(request))

    assert text == default_feedback(request, _results(request))


def test_sync_call_works_outside_event_loop() -> None:
    provider = ScriptedProvider([MODEL_TEXT])
    writer = LLMFeedbackWriter(_gateway(provider))
    request = _request()

    assert writer(request, _results(request)) == MODEL_TEXT


def test_service_uses_llm_feedback_writer() -> None:
    provider = ScriptedProvider([MODEL_TEXT])
    writer = LLMFeedbackWriter(_gateway(provider))
    request = _request()

    suggestion = GradingAIService(writer, now=lambda: NOW).suggest(request)

    assert suggestion.feedback == MODEL_TEXT
    # 评语来自模型，分数仍必须来自确定性判定
    assert suggestion.suggested_score == 7.0
