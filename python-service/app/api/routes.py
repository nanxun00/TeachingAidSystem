"""提供进程存活检查和服务元数据，供运维探测与调用方联调。"""

from fastapi import APIRouter, Request

from app.core.config import SERVICE_VERSION, Settings
from app.schemas.response import APIResponse, HealthData, ServiceInfo

router = APIRouter(tags=["system"])


@router.get("/health", response_model=APIResponse[HealthData])
def health() -> APIResponse[HealthData]:
    """报告本进程可以响应 HTTP 请求，无需连接 Java 或模型服务。"""
    return APIResponse(data=HealthData(status="ok"))


@router.get("/api/v1/info", response_model=APIResponse[ServiceInfo])
def service_info(request: Request) -> APIResponse[ServiceInfo]:
    """返回当前应用实例的名称、服务版本和运行环境。"""
    settings: Settings = request.app.state.settings
    return APIResponse(
        data=ServiceInfo(
            name=settings.app_name,
            version=SERVICE_VERSION,
            environment=settings.app_env,
        )
    )
