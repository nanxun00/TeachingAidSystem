"""显式注入的离线适配器。测试提供全部文本、向量与可读资源。"""

from collections.abc import Mapping, Sequence

from app.contracts.identity import VerifiedUserContext
from app.contracts.resources import ResourceRef
from app.core.exceptions import ModelUnavailableError, ResourceNotFoundError
from app.platform.model_gateway import ChatMessage


class FakeModelProvider:
    def __init__(
        self, *, reply: str | None = None, vectors: Mapping[str, Sequence[float]] | None = None,
    ) -> None:
        self.reply = reply
        self.vectors = vectors or {}

    async def chat(self, messages: Sequence[ChatMessage], *, model: str) -> str:
        if self.reply is None:
            raise ModelUnavailableError()
        return self.reply

    async def embed(self, texts: Sequence[str], *, model: str) -> list[list[float]]:
        try:
            return [list(self.vectors[text]) for text in texts]
        except KeyError:
            raise ModelUnavailableError() from None


class FakeJavaClient:
    def __init__(
        self, *, principal: VerifiedUserContext, resources: Sequence[ResourceRef],
    ) -> None:
        self.owner = (principal.tenant_id, principal.user_id)
        self.resources = {ref.resource_id: ref.model_copy(deep=True) for ref in resources}

    async def get_resource(self, resource_id: str, principal: VerifiedUserContext) -> ResourceRef:
        resource = self.resources.get(resource_id)
        if resource is None or self.owner != (principal.tenant_id, principal.user_id):
            raise ResourceNotFoundError()
        return resource.model_copy(deep=True)
