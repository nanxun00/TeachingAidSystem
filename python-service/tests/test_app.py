"""验证对外 HTTP 契约、配置来源以及异常在响应和应用日志中的表现。"""

import logging
import tomllib
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from fastapi import FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from app.core.config import SERVICE_ROOT, SERVICE_VERSION, Settings
from app.core.logging import configure_logging
from app.main import create_app

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def settings() -> Settings:
    return Settings(_env_file=None, app_name="Test AI Service", app_env="test", log_level="INFO")


@pytest.fixture
def application(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture
async def client(application: FastAPI) -> AsyncIterator[AsyncClient]:
    async with application.router.lifespan_context(application):
        async with AsyncClient(
            transport=ASGITransport(app=application, raise_app_exceptions=False),
            base_url="http://test",
        ) as test_client:
            yield test_client


async def test_health(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"code": "OK", "message": "success", "data": {"status": "ok"}}


async def test_info(client: AsyncClient) -> None:
    response = await client.get("/api/v1/info")
    assert response.status_code == 200
    assert response.json() == {
        "code": "OK",
        "message": "success",
        "data": {"name": "Test AI Service", "version": SERVICE_VERSION, "environment": "test"},
    }


async def test_http_errors(application: FastAPI, client: AsyncClient) -> None:
    @application.get("/test/auth")
    def auth() -> None:
        raise HTTPException(401, detail="private-value", headers={"WWW-Authenticate": "Bearer"})

    missing = await client.get("/missing")
    wrong_method = await client.post("/health")
    unauthorized = await client.get("/test/auth")
    for response, status in [(missing, 404), (wrong_method, 405), (unauthorized, 401)]:
        assert response.status_code == status
        assert response.json() == {"code": "HTTP_ERROR", "message": "Request failed", "data": None}
    assert "GET" in wrong_method.headers["allow"]
    assert unauthorized.headers["www-authenticate"] == "Bearer"


async def test_validation_error_contract(application: FastAPI, client: AsyncClient) -> None:
    @application.get("/test/number")
    def number(value: int) -> int:
        return value

    invalid = await client.get("/test/number", params={"value": "private-value"})
    assert invalid.status_code == 422
    assert invalid.json() == {
        "code": "VALIDATION_ERROR", "message": "Request validation failed", "data": None
    }
    schema = (await client.get("/openapi.json")).json()
    responses = schema["paths"]["/test/number"]["get"]["responses"]
    documented = responses["422"] if "422" in responses else responses["4XX"]
    assert documented["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/ErrorResponse"
    }


async def test_internal_error_logs_type_only(
    application: FastAPI,
    client: AsyncClient,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    @application.get("/test/failure")
    def failure() -> None:
        raise RuntimeError("private-value")

    # 应用日志关闭了根记录器传播，将捕获器挂在真实记录器上。
    logger = logging.getLogger("teaching_aid")
    monkeypatch.setattr(logger, "handlers", [*logger.handlers, caplog.handler])
    response = await client.get("/test/failure")
    assert response.status_code == 500
    assert response.json() == {
        "code": "INTERNAL_ERROR", "message": "Internal server error", "data": None
    }
    assert (
        "teaching_aid", logging.ERROR, "Unhandled exception type=RuntimeError"
    ) in caplog.record_tuples
    assert "private-value" not in caplog.text


def test_environment_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("APP_NAME=From dotenv\nJAVA_SERVICE_URL=http://java:8080\n", encoding="utf-8")
    monkeypatch.setenv("APP_NAME", "From environment")
    config = Settings(_env_file=env_file)
    assert config.app_name == "From environment"
    assert str(config.java_service_url) == "http://java:8080/"
    monkeypatch.setenv("JAVA_SERVICE_URL", "invalid-url")
    with pytest.raises(ValidationError):
        Settings(_env_file=env_file)


def test_service_version_matches_project() -> None:
    with (SERVICE_ROOT / "pyproject.toml").open("rb") as metadata:
        assert SERVICE_VERSION == tomllib.load(metadata)["project"]["version"]


async def test_openapi_and_docs(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["version"] == SERVICE_VERSION
    for path in ("/health", "/api/v1/info"):
        responses = schema["paths"][path]["get"]["responses"]
        assert "$ref" in responses["200"]["content"]["application/json"]["schema"]
        for status in ("4XX", "500"):
            assert responses[status]["content"]["application/json"]["schema"] == {
                "$ref": "#/components/schemas/ErrorResponse"
            }
    error_schema = schema["components"]["schemas"]["ErrorResponse"]
    assert set(error_schema["required"]) == {"code", "message", "data"}
    assert error_schema["properties"]["data"]["type"] == "null"
    assert (await client.get("/docs")).status_code == 200


def test_logging_is_idempotent(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    logger = logging.getLogger("teaching_aid")
    monkeypatch.setattr(logger, "handlers", [])
    configure_logging(settings.log_level)
    handlers = logger.handlers.copy()
    assert len(handlers) == 1
    configure_logging(settings.log_level)
    assert logger.handlers == handlers
