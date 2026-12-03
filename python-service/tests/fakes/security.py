"""合成凭据与资源授权表，仅供测试显式注入。"""

from pydantic import SecretStr

from app.contracts.identity import DelegatedOperation, VerifiedDelegation
from app.core.exceptions import AuthenticationError, AuthorizationError


class FakeIdentityVerifier:
    def __init__(self, credentials: dict[tuple[str, str], VerifiedDelegation]) -> None:
        self.credentials = credentials

    async def verify(
        self, service_credential: SecretStr, delegation_credential: SecretStr, *, request_id: str,
    ) -> VerifiedDelegation:
        # 测试预先登记成对凭据，用于复现服务与委托不匹配时的拒绝路径。
        pair = service_credential.get_secret_value(), delegation_credential.get_secret_value()
        delegation = self.credentials.get(pair)
        if delegation is None:
            raise AuthenticationError()
        principal = delegation.principal.model_copy(update={"request_id": request_id})
        return delegation.model_copy(update={"principal": principal})


class FakeResourceAuthorizer:
    def __init__(self, grants: set[tuple[str, str | None, str, DelegatedOperation]]) -> None:
        self.grants = grants

    async def authorize(self, delegation: VerifiedDelegation, target: DelegatedOperation) -> None:
        user = delegation.principal
        if (delegation.service.service_id, user.tenant_id, user.user_id, target) not in self.grants:
            raise AuthorizationError()
