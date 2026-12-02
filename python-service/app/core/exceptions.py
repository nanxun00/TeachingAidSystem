"""Service 异常只定义业务类别和重试属性。异常参数可能携带内部诊断。"""

from app.contracts.common import ErrorCode


class ServiceError(Exception):
    code = ErrorCode.INTERNAL_ERROR
    # HTTP 适配器使用这条固定摘要。异常构造参数可能包含学生作答等原始输入。
    public_message = "Internal service error"
    # 子类可标记临时故障；调用方仍须根据操作幂等性和剩余预算决定是否重试。
    retryable = False


class ValidationError(ServiceError):
    code = ErrorCode.VALIDATION_ERROR
    public_message = "Request validation failed"


class AuthenticationError(ServiceError):
    code = ErrorCode.UNAUTHENTICATED
    public_message = "Authentication required"


class AuthorizationError(ServiceError):
    code = ErrorCode.PERMISSION_DENIED
    public_message = "Permission denied"


class ResourceNotFoundError(ServiceError):
    code = ErrorCode.RESOURCE_NOT_FOUND
    public_message = "Resource not found"


class ConflictError(ServiceError):
    code = ErrorCode.CONFLICT
    public_message = "Conflicting request"


class RateLimitError(ServiceError):
    code = ErrorCode.RATE_LIMITED
    public_message = "Rate limit exceeded"
    retryable = True


class DependencyUnavailableError(ServiceError):
    code = ErrorCode.DEPENDENCY_UNAVAILABLE
    public_message = "Dependency unavailable"
    retryable = True


class InternalServiceError(ServiceError):
    """未知故障默认不自动重试。"""


class ModelUnavailableError(DependencyUnavailableError):
    code = ErrorCode.MODEL_UNAVAILABLE
    public_message = "Model unavailable"
