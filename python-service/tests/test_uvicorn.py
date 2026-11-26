"""通过回环 HTTP 和独立进程的完整输出验证实际部署边界。"""

import os
import re
import subprocess
import sys
import time
from pathlib import Path
from uuid import UUID

import httpx
import pytest

from app.core.config import SERVICE_ROOT


def server_environment() -> dict[str, str]:
    # 显式覆盖服务配置，使真实子进程也与开发者本地 .env 隔离。
    return {
        **os.environ,
        "APP_ENV": "test",
        "APP_NAME": "HTTP test service",
        "LOG_LEVEL": "INFO",
        "JAVA_SERVICE_URL": "http://localhost:8080",
    }


@pytest.mark.parametrize("documented_launch", [True, False], ids=["documented", "default-access"])
def test_uvicorn_access_log(tmp_path: Path, documented_launch: bool) -> None:
    env = server_environment()
    target = "app.main:app"
    flags = ["--no-access-log"]
    if not documented_launch:
        # 使用默认访问日志开关，并仅在测试进程中添加会抛出异常的动态路由。
        (tmp_path / "probe.py").write_text(
            'from app.main import app\n'
            '@app.get("/test/{student}")\n'
            'def failure(student: str):\n'
            '    raise RuntimeError(student)\n',
            encoding="utf-8",
        )
        target = "probe:app"
        flags = ["--app-dir", str(tmp_path)]

    log = tmp_path / "uvicorn.log"
    with log.open("wb") as output:
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", target, "--host", "127.0.0.1", "--port", "0", *flags],
            cwd=SERVICE_ROOT, env=env, stdout=output, stderr=subprocess.STDOUT,
        )
        try:
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                logs = log.read_text(encoding="utf-8")
                match = re.search(r"Uvicorn running on (http://127\.0\.0\.1:\d+)", logs)
                if match:
                    break
                assert process.poll() is None, logs
                time.sleep(0.02)
            else:
                pytest.fail("Uvicorn startup timed out")

            with httpx.Client(base_url=match[1], timeout=3, trust_env=False) as client:
                health = client.get("/health?query=PRIVATE-query", headers={"X-Request-ID": "java.01"})
                assert health.status_code == 200
                assert health.json() == {"code": "OK", "message": "success", "data": {"status": "ok"}}
                assert health.headers["x-request-id"] == "java.01"
                for route in ("/api/v1/info", "/openapi.json", "/docs"):
                    response = client.get(route)
                    assert response.status_code == 200
                    assert UUID(response.headers["x-request-id"]).version == 4

                    if route == "/api/v1/info":
                        assert response.json()["data"]["name"] == "HTTP test service"
                    elif route == "/openapi.json":
                        assert set(response.json()["paths"]) == (
                            {"/health", "/api/v1/info"} if documented_launch
                            else {"/health", "/api/v1/info", "/test/{student}"}
                        )
                    else:
                        assert "Swagger UI" in response.text

                missing = client.post(
                    "/PRIVATE-student", content=b"PRIVATE-body",
                    headers={"Authorization": "Bearer PRIVATE-token", "X-Request-ID": "PRIVATE/bad"},
                )
                assert missing.status_code == 404
                missing_id = missing.headers["x-request-id"]
                assert UUID(missing_id).version == 4
                if not documented_launch:
                    failed = client.get("/test/PRIVATE-exception", headers={"X-Request-ID": "fail.01"})
                    assert failed.status_code == 500
                    assert failed.headers["x-request-id"] == "fail.01"
                    assert failed.json()["code"] == "INTERNAL_ERROR"
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                raise

    logs = log.read_text(encoding="utf-8")
    assert "PRIVATE" not in logs
    assert logs.count("teaching_aid.access ") == (5 if documented_launch else 6)
    assert re.search(r"request_id=java\.01 HTTP method=GET path=/health status=200 duration_ms=\d+\.\d+", logs)
    assert f"request_id={missing_id} HTTP method=POST path=<unmatched> status=404" in logs
    if not documented_launch:
        assert "request_id=fail.01 HTTP method=GET path=/test/{student} status=500" in logs
        assert "request_id=fail.01 Unhandled exception type=RuntimeError" in logs
    assert "Application shutdown complete" in logs


def test_invalid_configuration_refuses_startup_without_echoing_values() -> None:
    env = server_environment()
    env.update(JAVA_SERVICE_URL="PRIVATE-config-token", LOG_LEVEL="PRIVATE-invalid-level")
    result = subprocess.run(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--no-access-log", "--port", "0"],
        cwd=SERVICE_ROOT, env=env, capture_output=True, text=True, timeout=10,
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0
    assert "java_service_url" in output and "log_level" in output
    assert "PRIVATE" not in output
    assert "Application startup complete" not in output
