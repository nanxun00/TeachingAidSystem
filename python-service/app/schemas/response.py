"""系统接口的 JSON 响应模型，供运行时校验和 OpenAPI 共用。"""

from typing import Generic, Literal, TypeVar

from pydantic import BaseModel

DataT = TypeVar("DataT")
ErrorCode = Literal["HTTP_ERROR", "VALIDATION_ERROR", "INTERNAL_ERROR"]


class APIResponse(BaseModel, Generic[DataT]):
    """用 data 的类型描述各接口的返回值，统一保留 code 和 message。"""

    code: str = "OK"
    message: str = "success"
    data: DataT | None = None


class ErrorResponse(APIResponse[None]):
    """失败时三个字段都要返回，data 固定为 null，code 取实际错误码。"""

    code: ErrorCode
    message: str
    data: None


class HealthData(BaseModel):
    """当前进程的存活状态。"""

    status: str


class ServiceInfo(BaseModel):
    """对调用方公开的服务元数据。"""

    name: str
    version: str
    environment: str
