"""main.py 提供 Uvicorn 加载的 app.main:app 和可注入配置的应用工厂。

工厂组装系统路由、日志生命周期和异常处理器。错误响应沿用 schemas 中的
ErrorResponse，外层追踪中间件为成功和失败响应统一写入 Request ID。
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.api.paper_parse import router as paper_parse_router
from app.api.routes import router
from app.api.v1.document import router as document_router
from app.core.config import SERVICE_VERSION, Settings
from app.core.logging import configure_logging
from app.core.request_logging import TracedFastAPI
from app.schemas.response import ErrorCode, ErrorResponse

logger = logging.getLogger("teaching_aid")


def error_response(status: int, code: ErrorCode, message: str) -> JSONResponse:
    """用 HTTP 状态 status、业务错误码 code 和公开的 message 构造 JSONResponse。"""
    return JSONResponse(
        status_code=status,
        content=ErrorResponse(code=code, message=message, data=None).model_dump(),
    )


def create_app(
    settings: Settings | None = None,
    *,
    include_document_routes: bool = False,
) -> FastAPI:
    """返回已注册路由及异常处理器的 FastAPI 实例。

    settings 可由测试注入。省略时立即读取部署配置，校验失败会中止应用创建。
    """
    config = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        """在框架开始处理请求前配置日志，yield 后在正常关闭时记录停止事件。"""
        configure_logging(config.log_level)
        logger.info("Service started version=%s environment=%s", SERVICE_VERSION, config.app_env)
        yield
        logger.info("Service stopped")

    # 此处只声明 OpenAPI 契约，实际响应头在中间件发送 ASGI 消息时写入。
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
    application.include_router(paper_parse_router)
    if config.enable_paper_learning_routes:
        from app.api.student_analysis import router as analysis_router
        from app.api.teacher_paper import router as teacher_router

        application.include_router(teacher_router)
        application.include_router(analysis_router)
    if include_document_routes:
        application.include_router(document_router)

    @application.exception_handler(HTTPException)
    async def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
        """根据 exc 返回统一错误正文，保留调用方需要的状态码及 Allow 等协议头。"""
        response = error_response(exc.status_code, "HTTP_ERROR", "Request failed")
        if exc.headers:
            response.headers.update(exc.headers)
        return response

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        """为请求校验失败返回统一 422 响应，避免回显 exc 中携带的原始输入。"""
        return error_response(422, "VALIDATION_ERROR", "Request validation failed")

    @application.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        """记录 exc 的类型并构造公开的 500 响应，避免把学生输入写入日志或正文。"""
        logger.error("Unhandled exception type=%s", type(exc).__name__)
        return error_response(500, "INTERNAL_ERROR", "Internal server error")

    return application


app = create_app()
