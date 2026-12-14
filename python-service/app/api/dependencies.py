"""FastAPI 装配入口。每个应用实例可独立注入适配器；默认调用明确报告不可用。"""

from typing import Annotated

from fastapi import Depends, Request

from app.contracts.identity import VerifiedUserContext
from app.core.exceptions import (
    AuthenticationError,
    DependencyUnavailableError,
    ModelUnavailableError,
)
from app.integrations.java_client import JavaClient
from app.modules.knowledge_engine.document.service import (
    DocumentApplicationService,
)
from app.platform.model_gateway import ModelGateway, ModelProvider


def get_model_provider() -> ModelProvider:
    raise ModelUnavailableError()


def get_model_gateway(
    request: Request, provider: Annotated[ModelProvider, Depends(get_model_provider)],
) -> ModelGateway:
    return ModelGateway(provider, request.app.state.settings)


def get_java_client() -> JavaClient:
    raise DependencyUnavailableError()


def get_document_principal() -> VerifiedUserContext:
    raise AuthenticationError()


def get_document_service(request: Request) -> DocumentApplicationService:
    service = getattr(request.app.state, "document_service", None)
    if not isinstance(service, DocumentApplicationService):
        raise DependencyUnavailableError()
    return service
