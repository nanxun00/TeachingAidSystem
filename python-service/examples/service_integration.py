"""合成文本的 Service 接入示例。测试显式挂载本路由，系统应用不挂载。"""

from typing import Annotated

from fastapi import Depends

from app.api.dependencies import get_model_gateway
from app.api.responses import platform_router, success
from app.contracts.common import Contract, Envelope
from app.platform.model_gateway import ChatMessage, ModelGateway, Text


class ExampleRequest(Contract):
    text: Text


class ExampleResult(Contract):
    reply: Text


class ExampleService:
    def __init__(self, gateway: ModelGateway) -> None:
        self.gateway = gateway

    async def run(self, request: ExampleRequest) -> ExampleResult:
        result = await self.gateway.chat([ChatMessage(role="user", content=request.text)])
        return ExampleResult(reply=result.text)


def get_example_service(gateway: Annotated[ModelGateway, Depends(get_model_gateway)]) -> ExampleService:
    return ExampleService(gateway)


router = platform_router()


@router.post("/example/message", response_model=Envelope[ExampleResult])
async def example_message(
    body: ExampleRequest, service: Annotated[ExampleService, Depends(get_example_service)],
) -> Envelope[ExampleResult]:
    # 平台路由统一将模型不可用等 ServiceError 映射到安全响应。
    return success(await service.run(body))
