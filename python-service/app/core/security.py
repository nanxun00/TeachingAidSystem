"""受保护操作的统一入口。验证协议与 Java 对齐后由装配层提供。"""

from datetime import UTC, datetime
from typing import Protocol

from pydantic import SecretStr

from app.contracts.identity import DelegatedOperation, VerifiedDelegation, VerifiedUserContext
from app.core.exceptions import AuthenticationError, AuthorizationError


class IdentityVerifier(Protocol):
    async def verify(
        self, service_credential: SecretStr, delegation_credential: SecretStr, *, request_id: str,
    ) -> VerifiedDelegation:
        """验证服务及用户委托凭据，并核对两者绑定。凭据内容及来源 TBD。"""
        ...


class ResourceAuthorizer(Protocol):
    async def authorize(self, delegation: VerifiedDelegation, target: DelegatedOperation) -> None:
        """核对当前角色、租户、目标资源及操作权限。拒绝时抛 AuthorizationError。"""
        ...


async def require_authorized_user(
    target: DelegatedOperation, *, request_id: str,
    service_credential: SecretStr | None, delegation_credential: SecretStr | None,
    verifier: IdentityVerifier | None = None, authorizer: ResourceAuthorizer | None = None,
) -> VerifiedUserContext:
    """仅从经验证且授权本次操作的委托返回用户，调用方传入的目标不授予权限。"""
    if verifier is None or service_credential is None or delegation_credential is None:
        raise AuthenticationError()
    # 两份凭据一起交给验证器，由它确认调用服务有权代表这名用户。
    delegation = await verifier.verify(service_credential, delegation_credential, request_id=request_id)
    user = delegation.principal
    if user.expires_at <= datetime.now(UTC) or user.request_id != request_id:
        raise AuthenticationError()
    # 先对照凭据中的委托范围，再查询当前资源授权。即使委托尚未过期，用户权限也可能已撤回。
    if target != delegation.operation or authorizer is None:
        raise AuthorizationError()
    await authorizer.authorize(delegation, target)
    return user
