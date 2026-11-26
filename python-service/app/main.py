"""组装 FastAPI 应用，管理服务生命周期并将异常转换为统一的 HTTP 响应。"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.api.routes import router
from app.core.config import SERVICE_VERSION, Settings
from app.core.logging import configure_logging
from app.core.request_logging import TracedFastAPI
from app.schemas.response import ErrorCode, ErrorResponse

logger = logging.getLogger("teaching_aid")


def error_response(status: int, code: ErrorCode, message: str) -> JSONResponse:
    """保留 HTTP 状态码，正文只写接口约定公开的错误信息。"""
    return JSONResponse(
        status_code=status,
        content=ErrorResponse(code=code, message=message, data=None).model_dump(),
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    """创建服务实例。启动入口读取部署配置，测试可传入独立的配置对象。"""
    config = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        configure_logging(config.log_level)
        logger.info("Service started version=%s environment=%s", SERVICE_VERSION, config.app_env)
        yield
        logger.info("Service stopped")

    trace_headers = {
        "X-Request-ID": {
            "description": "本次请求实际采用的关联 ID。",
            "schema": {"type": "string"},
        }
    }
    application = TracedFastAPI(
        title=config.app_name,
        version=SERVICE_VERSION,
        lifespan=lifespan,
        responses={
            200: {"headers": trace_headers},
            # 有入参的路由也使用统一的 4XX 模型，与校验异常处理器一致。
            "4XX": {
                "model": ErrorResponse,
                "headers": trace_headers,
                "description": "HTTP 请求错误，或请求参数校验失败（422）。",
            },
            500: {
                "model": ErrorResponse,
                "headers": trace_headers,
                "description": "未处理异常返回 INTERNAL_ERROR，data 为 null。",
            },
        },
    )
    application.state.settings = config
    application.include_router(router)

    @application.exception_handler(HTTPException)
    async def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
        # 保留 Allow、WWW-Authenticate 等协议头，正文使用公开消息。
        response = error_response(exc.status_code, "HTTP_ERROR", "Request failed")
        if exc.headers:
            response.headers.update(exc.headers)
        return response

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return error_response(422, "VALIDATION_ERROR", "Request validation failed")

    @application.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        # 异常消息可能含学生输入，应用日志只记录异常类型。
        logger.error("Unhandled exception type=%s", type(exc).__name__)
        return error_response(500, "INTERNAL_ERROR", "Internal server error")

    return application


app = create_app()
