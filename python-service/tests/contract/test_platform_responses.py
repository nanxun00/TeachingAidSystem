"""新路由的响应适配与系统、Java 兼容边界。"""

import httpx
import pytest
from fastapi import HTTPException

from app.api.responses import platform_router, success
from app.contracts.common import Envelope
from app.core import exceptions as errors
from app.main import create_app


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
@pytest.mark.parametrize(("error", "status", "code", "retryable"), [
    (errors.ValidationError, 422, "VALIDATION_ERROR", False),
    (errors.AuthenticationError, 401, "UNAUTHENTICATED", False),
    (errors.AuthorizationError, 403, "PERMISSION_DENIED", False),
    (errors.ResourceNotFoundError, 404, "RESOURCE_NOT_FOUND", False),
    (errors.ConflictError, 409, "CONFLICT", False),
    (errors.RateLimitError, 429, "RATE_LIMITED", True),
    (errors.DependencyUnavailableError, 503, "DEPENDENCY_UNAVAILABLE", True),
    (errors.InternalServiceError, 500, "INTERNAL_ERROR", False),
    (RuntimeError, 500, "INTERNAL_ERROR", False),
])
async def test_service_errors_use_safe_messages_and_real_http_status(
    error: type[Exception], status: int, code: str, retryable: bool,
) -> None:
    router = platform_router()

    @router.get("/test/error")
    async def fail() -> None:
        raise error("PRIVATE-student-answer")

    app = create_app()
    app.include_router(router)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/test/error", headers={"X-Request-ID": "req-1"})
    assert response.status_code == status
    assert response.headers["x-request-id"] == "req-1"
    assert set(response.json()) == {"code", "message", "data", "requestId"}
    assert response.json()["requestId"] == "req-1"
    assert response.json()["code"] == code
    assert response.json()["data"] is None
    assert "PRIVATE" not in response.text
    if issubclass(error, errors.ServiceError):
        assert error.retryable is retryable


@pytest.mark.anyio
async def test_opt_in_success_validation_and_system_compatibility() -> None:
    app = create_app()
    # C1 /paper/parse 已按 Java 五路契约实装；其余建议路径仍未装配。
    assert set(app.openapi()["paths"]) == {"/health", "/api/v1/info", "/paper/parse"}
    router = platform_router()

    @router.get("/test/count", response_model=Envelope[dict[str, int]])
    async def count(value: int) -> Envelope[dict[str, int]]:
        return success({"count": value})

    @router.get("/test/http")
    async def http_error() -> None:
        raise HTTPException(405, detail="PRIVATE", headers={"Allow": "GET"})

    app.include_router(router)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        # 覆盖透传合法 ID 和替换非法 ID 两条路径，两者都要求正文回传最终采用的 ID。
        for request_id in ("explicit-01", "bad/header"):
            response = await client.get("/test/count?value=2", headers={"X-Request-ID": request_id})
            actual = response.headers["x-request-id"]
            assert (actual == request_id) == (request_id == "explicit-01")
            assert response.json() == {"code": "SUCCESS", "message": "操作成功",
                                       "data": {"count": 2}, "requestId": actual}
        invalid = await client.get("/test/count?value=PRIVATE")
        assert invalid.status_code == 422 and invalid.json()["code"] == "VALIDATION_ERROR"
        assert invalid.json()["requestId"] == invalid.headers["x-request-id"]
        assert "PRIVATE" not in invalid.text
        http = await client.get("/test/http")
        assert http.status_code == 405 and http.headers["allow"] == "GET"
        assert "PRIVATE" not in http.text
        for path in ("/health", "/api/v1/info"):
            old = await client.get(path)
            assert old.status_code == 200 and old.json()["code"] == "OK"
            assert set(old.json()) == {"code", "message", "data"}
        for path in ("/analysis", "/paper/generate", "/material/parse", "/graph/summarize"):
            missing = await client.post(path, json={})
            assert missing.status_code == 404
            assert missing.json() == {"code": "HTTP_ERROR", "message": "Request failed", "data": None}

    # 仅在装配测试路由后生成测试应用的 schema。
    schema = create_app()
    schema.include_router(router)
    paths = schema.openapi()["paths"]
    for status in ("4XX", "422", "500", "5XX"):
        response = paths["/test/count"]["get"]["responses"][status]
        assert response["content"]["application/json"]["schema"]["$ref"].endswith("/ErrorEnvelope")
        assert "X-Request-ID" in response["headers"]
