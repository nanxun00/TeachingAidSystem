"""从纯 Service 到测试专用 Router，再到应用级依赖覆盖。"""

import asyncio
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from pydantic import ValidationError as SchemaError

from app.api.dependencies import get_java_client, get_model_provider
from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ResourceRef
from app.core import exceptions as errors
from app.core.config import Settings
from app.main import create_app
from app.platform.model_gateway import ChatMessage, ModelGateway
from examples.service_integration import ExampleRequest, ExampleService, router
from tests.fakes.integrations import FakeJavaClient, FakeModelProvider


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_service_with_injected_gateway() -> None:
    class RecordingProvider(FakeModelProvider):
        async def chat(self, messages: Sequence[ChatMessage], *, model: str) -> str:
            assert model == "chat-v2"
            assert list(messages) == [ChatMessage(role="user", content="demo input")]
            return "demo output"

    gateway = ModelGateway(RecordingProvider(), Settings(chat_model="chat-v2"))
    result = await ExampleService(gateway).run(ExampleRequest(text="demo input"))
    assert result.reply == "demo output"


@pytest.mark.anyio
async def test_router_dependency_override_and_error_contract() -> None:
    app = create_app()
    app.include_router(router)
    assert "/example/message" not in create_app().openapi()["paths"]
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        headers = {"X-Request-ID": "example-1"}
        body = {"text": "PRIVATE-synthetic-input"}
        unavailable = await client.post("/example/message", json=body, headers=headers)
        assert unavailable.status_code == 503
        assert unavailable.json()["code"] == "MODEL_UNAVAILABLE"
        assert unavailable.json()["requestId"] == unavailable.headers["x-request-id"] == "example-1"
        assert "PRIVATE" not in unavailable.text

        app.dependency_overrides[get_model_provider] = lambda: FakeModelProvider(reply="fixture")
        response = await client.post("/example/message", json=body, headers=headers)
        assert response.status_code == 200
        assert response.json()["data"] == {"reply": "fixture"}
        assert response.json()["requestId"] == response.headers["x-request-id"] == "example-1"

        invalid = await client.post("/example/message", json={"text": " "})
        assert invalid.status_code == 422 and invalid.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.anyio
async def test_timeout_cancels_provider_without_retry() -> None:
    calls = []
    cancelled = asyncio.Event()

    class SlowProvider(FakeModelProvider):
        async def chat(self, messages: Sequence[ChatMessage], *, model: str) -> str:
            calls.append(model)
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()
            return "unreachable"

    gateway = ModelGateway(SlowProvider(), Settings(model_timeout_seconds=0.02))
    with pytest.raises(errors.ModelUnavailableError):
        await gateway.chat([ChatMessage(role="user", content="demo")])
    assert cancelled.is_set() and calls == ["local-chat"]


@pytest.mark.anyio
async def test_provider_failure_and_rate_limit() -> None:
    class FailedProvider(FakeModelProvider):
        async def chat(self, messages: Sequence[ChatMessage], *, model: str) -> str:
            raise OSError("PRIVATE-response")

        async def embed(self, texts: Sequence[str], *, model: str) -> list[list[float]]:
            raise errors.RateLimitError()

    gateway = ModelGateway(FailedProvider(), Settings())
    with pytest.raises(errors.ModelUnavailableError) as failure:
        await gateway.chat([ChatMessage(role="user", content="demo")])
    assert "PRIVATE" not in str(failure.value)
    with pytest.raises(errors.RateLimitError):
        await gateway.embed(["demo"])


@pytest.mark.anyio
async def test_embedding_order_model_and_validation() -> None:
    gateway = ModelGateway(
        FakeModelProvider(reply=" ", vectors={"one": [1.0, 0.0], "two": [0.0, 1.0]}),
        Settings(embedding_model="fixture-v1"),
    )
    result = await gateway.embed(["two", "one", "two"])
    assert result.model == "fixture-v1"
    assert result.vectors == [[0.0, 1.0], [1.0, 0.0], [0.0, 1.0]]
    with pytest.raises(errors.ValidationError):
        await gateway.embed([" "])
    with pytest.raises(errors.ValidationError):
        await gateway.embed("single string")
    with pytest.raises(errors.ValidationError):
        await gateway.chat([])
    with pytest.raises(errors.ModelUnavailableError):
        await gateway.chat([ChatMessage(role="user", content="demo")])


@pytest.mark.anyio
@pytest.mark.parametrize("vectors", [[], [[], []], [[1.0], [1.0, 2.0]], [[float("nan")], [0.0]]])
async def test_malformed_embedding_result(vectors: list[list[float]]) -> None:
    class MalformedProvider(FakeModelProvider):
        async def embed(self, texts: Sequence[str], *, model: str) -> list[list[float]]:
            return vectors

    gateway = ModelGateway(MalformedProvider(), Settings())
    with pytest.raises(errors.ModelUnavailableError):
        await gateway.embed(["one", "two"])


@pytest.mark.parametrize("value", ["0", "inf", "nan"])
def test_model_timeout_must_be_positive_and_finite(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("MODEL_TIMEOUT_SECONDS", value)
    with pytest.raises(SchemaError):
        Settings()


@pytest.mark.anyio
async def test_java_fixture_scope_version_and_independent_snapshots() -> None:
    principal = VerifiedUserContext(
        user_id="fixture-user", tenant_id="fixture-tenant", roles=("reader",),
        token_issuer="fixture", token_audience=("test",), request_id="example-1",
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )
    resource = ResourceRef.model_validate({
        "resourceId": "r1", "resourceVersion": "03", "courseId": "course",
        "resourceType": "DOCUMENT", "objectRef": {"bucket": "fixture", "objectKey": "demo"},
        "fileName": "demo.txt", "mimeType": "text/plain",
    })
    client = FakeJavaClient(principal=principal, resources=[resource])
    resource.file_name = "changed-before-read"
    snapshot = await client.get_resource("r1", principal)
    assert snapshot.file_name == "demo.txt" and snapshot.resource_version == "03"
    snapshot.object_ref.object_key = "changed-after-read"
    assert (await client.get_resource("r1", principal)).object_ref.object_key == "demo"
    for other in ({"user_id": "other"}, {"tenant_id": "other"}):
        with pytest.raises(errors.ResourceNotFoundError):
            await client.get_resource("r1", principal.model_copy(update=other))
    with pytest.raises(errors.ResourceNotFoundError):
        await client.get_resource("missing", principal)
    with pytest.raises(errors.DependencyUnavailableError):
        get_java_client()
