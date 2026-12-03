"""新平台路由显式使用 platform_router() 与 success()，沿用外层追踪上下文。"""

import logging
from collections.abc import Awaitable, Callable

from fastapi import APIRouter, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from starlette.exceptions import HTTPException

from app.contracts.common import Envelope, ErrorCode, ErrorEnvelope
from app.core import exceptions as errors
from app.core.logging import request_id_context

logger = logging.getLogger("teaching_aid")

_STATUS = {
    ErrorCode.VALIDATION_ERROR: 422,
    ErrorCode.UNAUTHENTICATED: 401,
    ErrorCode.PERMISSION_DENIED: 403,
    ErrorCode.RESOURCE_NOT_FOUND: 404,
    ErrorCode.CONFLICT: 409,
    ErrorCode.RATE_LIMITED: 429,
    ErrorCode.DEPENDENCY_UNAVAILABLE: 503,
    ErrorCode.INTERNAL_ERROR: 500,
    ErrorCode.TASK_NOT_FOUND: 404,
    ErrorCode.TASK_NOT_CANCELLABLE: 409,
    ErrorCode.CONSTRAINT_UNSATISFIED: 422,
    ErrorCode.MODEL_UNAVAILABLE: 503,
}


def success[T](data: T, message: str = "操作成功") -> Envelope[T]:
    # 中间件已校验或生成本次 ID；取同一上下文值，正文才能与最终响应头一致。
    return Envelope(code="SUCCESS", message=message, data=data, request_id=request_id_context.get())


def _failure(code: ErrorCode, message: str, status: int) -> JSONResponse:
    envelope = ErrorEnvelope(code=code, message=message, data=None, request_id=request_id_context.get())
    # 保留显式赋值的 data:null，省略没有提供的可选 details。
    return JSONResponse(envelope.model_dump(mode="json", exclude_unset=True), status_code=status)


class PlatformRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        # 只包装选用 PlatformRoute 的操作，既有系统路由继续走应用工厂注册的处理器。
        handle = super().get_route_handler()

        async def respond(request: Request) -> Response:
            try:
                return await handle(request)
            except RequestValidationError:
                error = errors.ValidationError()
            except errors.ServiceError as exc:
                error = exc
            except HTTPException as exc:
                response = _failure(ErrorCode.HTTP_ERROR, "Request failed", exc.status_code)
                # 保留方法协商、认证挑战和重试所需的协议头，避免把内部异常的其他头带给客户端。
                for key, value in (exc.headers or {}).items():
                    if key.lower() in {"allow", "www-authenticate", "retry-after"}:
                        response.headers[key] = value
                return response
            except Exception as exc:
                logger.error("Unhandled platform exception type=%s", type(exc).__name__)
                error = errors.InternalServiceError()
            return _failure(error.code, error.public_message, _STATUS[error.code])

        return respond


def platform_router() -> APIRouter:
    """为匹配的平台操作声明与处理器相同的错误体，调用方声明成功模型。"""
    headers = {"X-Request-ID": {"schema": {"type": "string"}}}
    return APIRouter(
        route_class=PlatformRoute,
        responses={
            status: {"model": ErrorEnvelope, "headers": headers}
            for status in ("4XX", 422, "5XX", 500)
        },
    )
