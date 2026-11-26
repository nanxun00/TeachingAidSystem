"""在 HTTP 请求的完整生命周期内关联日志，并记录一条安全的访问事件。"""

import logging
import re
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.logging import request_id_context

logger = logging.getLogger("teaching_aid.access")
REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", re.ASCII)
DOC_PATHS = {"/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"}
HTTP_METHODS = {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "TRACE", "CONNECT"}


class RequestLoggingMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        values = Headers(scope=scope).getlist("x-request-id")
        if len(values) == 1 and REQUEST_ID_PATTERN.fullmatch(values[0]):
            request_id = values[0]
        else:
            request_id = uuid4().hex
        token = request_id_context.set(request_id)
        started = perf_counter()
        status = 500

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except Exception:
            # Starlette 返回 500 后仍会抛出原异常。保留服务器中止未完成响应的语义，
            # 只让固定错误跨越 ASGI 边界，避免 Uvicorn 再次输出包含用户输入的堆栈。
            raise RuntimeError("HTTP application failed") from None
        finally:
            try:
                route = getattr(scope.get("route"), "path_format", None)
                if route is None and scope["path"] in DOC_PATHS:
                    route = scope["path"]
                method = scope["method"]
                logger.info(
                    "HTTP method=%s path=%s status=%d duration_ms=%.2f",
                    method if method in HTTP_METHODS else "OTHER",
                    route or "<unmatched>",
                    status,
                    (perf_counter() - started) * 1000,
                )
            finally:
                request_id_context.reset(token)


class TracedFastAPI(FastAPI):
    def build_middleware_stack(self) -> ASGIApp:
        # 放在框架 500 处理器外层，错误响应也经过 send_with_id。
        return RequestLoggingMiddleware(super().build_middleware_stack())
