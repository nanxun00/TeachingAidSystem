"""test_uvicorn.py 通过本机回环 HTTP 和独立 Uvicorn 进程验证服务入口。

test_app.py 检查进程内的 ASGI 响应。TestClient 等进程内客户端看不到服务器
访问日志、异常重抛后的输出或启动失败的退出码，这些行为在本文件中核对。
请求和无效配置均使用可在日志中检索的合成标记。
"""

import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path
from uuid import UUID

import httpx
import pytest

from app.core.config import SERVICE_ROOT


def server_environment() -> dict[str, str]:
    """返回供子进程使用的环境副本，用已知值覆盖服务配置。"""
    return {
        **os.environ,
        "APP_ENV": "test",
        "APP_NAME": "HTTP test service",
        "LOG_LEVEL": "INFO",
        "CHAT_MODEL": "test-chat",
        "EMBEDDING_MODEL": "test-embedding",
        "MODEL_TIMEOUT_SECONDS": "5",
        "JAVA_SERVICE_URL": "http://localhost:8080",
    }


@pytest.mark.parametrize("documented_launch", [True, False], ids=["documented", "default-access"])
def test_uvicorn_access_log(tmp_path: Path, documented_launch: bool) -> None:
    """在 tmp_path 收集子进程输出，并用真实请求核对访问日志与响应 ID。

    documented_launch 为真时使用 README 的访问日志开关，为假时保留 Uvicorn
    默认开关并加载临时故障路由，以检查 500 经过服务器后是否泄露异常消息。
    """
    env = server_environment()
    target = "app.main:app"
    flags = ["--no-access-log"]
    if not documented_launch:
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
            # Windows terminate() forcefully calls TerminateProcess, so Uvicorn
            # cannot run its lifespan shutdown handler. Give it a process group
            # and send CTRL_BREAK_EVENT for a graceful, cross-platform shutdown.
            creationflags=(subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0),
        )
        try:
            # 端口 0 由系统分配。从启动日志读取实际端口，避免并行测试争用固定端口。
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
                            {"/health", "/api/v1/info", "/paper/parse"} if documented_launch
                            else {"/health", "/api/v1/info", "/paper/parse", "/test/{student}"}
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
            if os.name == "nt":
                process.send_signal(signal.CTRL_BREAK_EVENT)
            else:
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
    """核对配置无效时的进程退出码及完整输出，字段名可定位，合成输入值应被隐藏。"""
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
