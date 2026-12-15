"""模型网关出题器的离线测试。

全部使用替身提供模型回复，不访问网络；覆盖 JSON 解析、有限重试、失败报错
以及与 QuestionAIService 的联用。
"""

import json
from collections.abc import Sequence
from datetime import UTC, datetime

import pytest

from app.contracts.resources import RetrievalEvidence, SourceLocator
from app.core.config import Settings
from app.core.exceptions import ModelUnavailableError
from app.modules.question_ai.llm_generation import (
    GENERATION_FAILED_MESSAGE,
    LLMQuestionGenerator,
    build_messages,
)
from app.modules.question_ai.schemas import (
    DraftStatus,
    GenerationRequest,
    KnowledgePointStatus,
    KnowledgePointTag,
    QuestionType,
)
from app.modules.question_ai.service import QuestionAIService
from app.platform.model_gateway import ChatMessage, ModelGateway
from tests.fakes.integrations import FakeModelProvider

NOW = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)

ANSWER = "栈遵循后进先出，插入和删除都在栈顶进行。"


def anyio_backend() -> str:
    return "asyncio"


class ScriptedProvider:
    """按顺序返回预设回复；元素是异常时抛出。"""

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


def _model_payload() -> dict:
    return {
        "stem": "下列关于栈的叙述，正确的是（　）。",
        "standardAnswer": {"choice": "B"},
        "explanation": "栈只允许在一端插入和删除，遵循后进先出。",
        "score": 2.0,
        "difficulty": "EASY",
        "difficultyCoefficient": 0.35,
        "options": [
            {"key": "A", "content": "栈允许在两端插入和删除"},
            {"key": "B", "content": "栈遵循后进先出，操作在栈顶"},
        ],
    }


def _request() -> GenerationRequest:
    return GenerationRequest(
        course_id="course-ds-2024",
        question_type=QuestionType.SINGLE_CHOICE,
        requirement="出一道考查栈特性的单选题",
        knowledge_points=[
            KnowledgePointTag(
                kp_id="kp-ds-stack-001",
                name="栈",
                course_id="course-ds-2024",
                status=KnowledgePointStatus.CONFIRMED,
            )
        ],
        source_evidence=[
            RetrievalEvidence(
                resource_id="res-2024-ds-003",
                resource_version="v3",
                chunk_id="chunk-8f21c9a4",
                content=ANSWER,
                source_locator=SourceLocator(page_start=87),
                evidence_id="ev-0001",
                rank=1,
                retrieval_trace_id="trace-20261215-0001",
            )
        ],
    )


def _gateway(provider) -> ModelGateway:
    return ModelGateway(provider, Settings())


@pytest.mark.anyio
async def test_model_reply_becomes_a_draft() -> None:
    provider = FakeModelProvider(reply=json.dumps(_model_payload(), ensure_ascii=False))
    generator = LLMQuestionGenerator(_gateway(provider), now=lambda: NOW)
    request = _request()

    draft = await generator.agenerate(request)

    assert draft.stem == _model_payload()["stem"]
    assert draft.standard_answer == {"choice": "B"}
    assert [option.key for option in draft.options] == ["A", "B"]
    # 知识点、证据与草稿元数据由 C 填写，模型无法替换
    assert draft.knowledge_points == request.knowledge_points
    assert draft.source_evidence == request.source_evidence
    assert draft.generator_meta.generator == "LLM"
    assert draft.generator_meta.model_name == "local-chat"
    assert draft.status is DraftStatus.DRAFT


def test_prompt_carries_only_the_request_snapshot() -> None:
    request = _request()

    messages = build_messages(request)

    joined = "\n".join(message.content for message in messages)
    assert request.requirement in joined
    assert "kp-ds-stack-001" in joined
    assert ANSWER in joined
    assert request.question_type.value in joined


@pytest.mark.anyio
async def test_invalid_json_is_retried_limited_times() -> None:
    provider = ScriptedProvider(["这不是 JSON"] * 5)
    generator = LLMQuestionGenerator(_gateway(provider), max_attempts=2)
    with pytest.raises(ModelUnavailableError):
        await generator.agenerate(_request())

    assert len(provider.calls) == 2


@pytest.mark.anyio
async def test_missing_required_field_is_rejected() -> None:
    payload = _model_payload()
    payload.pop("stem")
    provider = ScriptedProvider([json.dumps(payload, ensure_ascii=False)])
    generator = LLMQuestionGenerator(_gateway(provider), max_attempts=2)

    with pytest.raises(ModelUnavailableError):
        await generator.agenerate(_request())


@pytest.mark.anyio
async def test_retryable_error_then_success() -> None:
    provider = ScriptedProvider(
        [ModelUnavailableError(), json.dumps(_model_payload(), ensure_ascii=False)]
    )
    generator = LLMQuestionGenerator(_gateway(provider), max_attempts=2)

    draft = await generator.agenerate(_request())

    assert draft.stem == _model_payload()["stem"]
    assert len(provider.calls) == 2


@pytest.mark.anyio
async def test_gateway_failure_is_reported_after_last_attempt() -> None:
    provider = ScriptedProvider([ModelUnavailableError()])
    generator = LLMQuestionGenerator(_gateway(provider), max_attempts=3)

    with pytest.raises(ModelUnavailableError):
        await generator.agenerate(_request())

    assert len(provider.calls) == 3


def test_sync_call_works_outside_event_loop() -> None:
    provider = FakeModelProvider(reply=json.dumps(_model_payload(), ensure_ascii=False))
    generator = LLMQuestionGenerator(_gateway(provider), now=lambda: NOW)

    draft = generator(_request())

    assert draft.stem == _model_payload()["stem"]


@pytest.mark.anyio
async def test_sync_call_inside_event_loop_is_rejected() -> None:
    provider = FakeModelProvider(reply=json.dumps(_model_payload(), ensure_ascii=False))
    generator = LLMQuestionGenerator(_gateway(provider))

    with pytest.raises(RuntimeError):
        generator(_request())


def test_service_generates_with_model_generator() -> None:
    provider = FakeModelProvider(reply=json.dumps(_model_payload(), ensure_ascii=False))
    generator = LLMQuestionGenerator(_gateway(provider), now=lambda: NOW)
    service = QuestionAIService(generator, now=lambda: NOW)

    draft = service.generate(_request())

    assert draft.status is DraftStatus.PENDING_REVIEW
    assert draft.quality_report is not None
    assert draft.quality_report.overall_passed


def test_failure_message_matches_confirmed_wording() -> None:
    # 负责人确认的提示语，锁定以免被无意改动（2026-12-15）
    assert GENERATION_FAILED_MESSAGE == "本次出题失败，请重试或手动出题"
