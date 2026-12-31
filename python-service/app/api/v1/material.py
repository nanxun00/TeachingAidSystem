"""Independent A-module adapter for POST /material/parse.

The router is intentionally not mounted by app.main. The technical owner registers
it after wiring the platform model provider.
"""

from typing import Annotated

from fastapi import Depends

from app.api.dependencies import get_model_gateway
from app.api.responses import platform_router
from app.modules.knowledge_engine.document.material import (
    LLMMaterialParser,
    MaterialParsingService,
)
from app.platform.model_gateway import ModelGateway
from app.schemas.ai_contracts import MaterialRequest, MaterialResponse

router = platform_router()


def get_material_parsing_service(
    gateway: Annotated[ModelGateway, Depends(get_model_gateway)],
) -> MaterialParsingService:
    return MaterialParsingService(LLMMaterialParser(gateway))


@router.post(
    "/material/parse",
    response_model=MaterialResponse,
    tags=["material"],
)
async def parse_material(
    payload: MaterialRequest,
    service: Annotated[
        MaterialParsingService,
        Depends(get_material_parsing_service),
    ],
) -> MaterialResponse:
    return await service.parse(payload)
