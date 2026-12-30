"""HTTP contract tests for the independent POST /material/parse adapter."""

import json

import httpx
import pytest

from app.api.dependencies import get_model_provider
from app.api.v1.material import router
from app.main import create_app
from app.modules.knowledge_engine.document.material import (
    ABSOLUTE_CONTENT_CHAR_LIMIT,
)
from tests.fakes.integrations import FakeModelProvider


def _valid_reply() -> str:
    return json.dumps(
        {
            "applicable": True,
            "title": "栈",
            "category": "数据结构",
            "summary": "栈采用后进先出访问原则。",
            "keyPoints": ["栈", "后进先出"],
        },
        ensure_ascii=False,
    )


def _app_with_reply(reply: str | None) -> object:
    app = create_app()
    app.include_router(router)
    app.dependency_overrides[get_model_provider] = lambda: FakeModelProvider(
        reply=reply
    )
    return app


@pytest.mark.anyio
async def test_material_route_returns_direct_java_contract_body() -> None:
    app = _app_with_reply(_valid_reply())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/material/parse",
            json={"content": "栈采用后进先出规则。"},
        )

    assert response.status_code == 200
    assert response.json() == {
        "title": "栈",
        "category": "数据结构",
        "summary": "栈采用后进先出访问原则。",
        "keyPoints": ["栈", "后进先出"],
    }
    assert "code" not in response.json()
    assert response.headers["x-request-id"]


@pytest.mark.anyio
async def test_material_route_rejects_blank_content_with_contract_error() -> None:
    app = _app_with_reply(_valid_reply())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/material/parse",
            json={"content": "   "},
        )

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert response.json()["message"] == "Material content must not be empty"
    assert response.json()["data"] is None
    assert response.json()["requestId"] == response.headers["x-request-id"]


@pytest.mark.anyio
async def test_material_route_reports_model_unavailable() -> None:
    app = _app_with_reply(None)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/material/parse",
            json={"content": "栈采用后进先出规则。"},
        )

    assert response.status_code == 503
    assert response.json()["code"] == "MODEL_UNAVAILABLE"
    assert response.json()["message"] == "Model unavailable"


@pytest.mark.anyio
async def test_material_route_distinguishes_too_long_content() -> None:
    app = _app_with_reply(_valid_reply())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/material/parse",
            json={"content": "课" * (ABSOLUTE_CONTENT_CHAR_LIMIT + 1)},
        )

    assert response.status_code == 422
    assert response.json()["message"] == "Material content is too long"


@pytest.mark.anyio
async def test_material_route_distinguishes_non_teaching_content() -> None:
    app = _app_with_reply(
        json.dumps(
            {"applicable": False, "reason": "没有教学内容"},
            ensure_ascii=False,
        )
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/material/parse",
            json={"content": "明天午饭吃什么"},
        )

    assert response.status_code == 422
    assert response.json()["message"] == "Material content is not teaching material"


@pytest.mark.anyio
async def test_material_route_is_not_mounted_by_default() -> None:
    app = create_app()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/material/parse",
            json={"content": "栈采用后进先出规则。"},
        )

    assert response.status_code == 404
