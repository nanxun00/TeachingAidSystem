"""request_logging.py 负责 HTTP 请求追踪、响应头回传及安全访问日志。

app.main 通过 TracedFastAPI 安装中间件，core.logging 从请求上下文读取 ID。
日志字段只取定位请求所需的信息，查询串、正文及认证头可能含教学数据或凭据。
"""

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
    """封装内层 ASGI 应用，使路由、异常处理器和日志过滤器共享本次 Request ID。"""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """从 scope 读取请求信息，透传 receive，通过 send 发送带 ID 的响应。

        非 HTTP 事件直接交给内层应用。HTTP 处理结束后恢复进入前的上下文。
        内层抛出的普通异常以固定消息的 RuntimeError 传给服务器。
        """
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # 只接受单个 1 至 64 字符的 ASCII 标识，首位为字母或数字，其余可含 .、_、-。
        # 重复头的含义不明确，非法值还可能伪造日志行，两种情况均生成新 ID。
        values = Headers(scope=scope).getlist("x-request-id")
        if len(values) == 1 and REQUEST_ID_PATTERN.fullmatch(values[0]):
            request_id = values[0]
        else:
            request_id = uuid4().hex
        token = request_id_context.set(request_id)
        started = perf_counter()
        # 尚未收到响应头时，500 是日志的回退值，不能据此确认客户端已收到响应。
        status = 500

        async def send_with_id(message: Message) -> None:
            """在响应头发出前写入最终 ID，并记下实际响应状态供访问日志使用。"""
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
                # 动态路径实参可能含学号。优先取路由模板，仅对已知文档页使用固定路径。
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
                # token 保存 set 前的绑定。即使写日志失败，也须恢复调用方原有的上下文。
                request_id_context.reset(token)


class TracedFastAPI(FastAPI):
    """在 FastAPI 构建中间件栈时安装追踪，让工厂和测试仍可在应用实例上注册路由。"""

    def build_middleware_stack(self) -> ASGIApp:
        """返回包住框架默认栈的 ASGI 应用，异常处理器发出的响应也经过 send_with_id。"""
        return RequestLoggingMiddleware(super().build_middleware_stack())
