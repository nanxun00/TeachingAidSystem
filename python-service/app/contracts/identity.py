"""内部身份契约，仅信任验证器的输出。HTTP 入参不得直接绑定这些类型。"""

from app.contracts.common import Contract, Identifier, UTCTimestamp


class VerifiedUserContext(Contract, frozen=True):
    user_id: Identifier
    # 冻结模型只阻止字段重新赋值；用 tuple 也能防止下游就地修改已核实的角色和权限。
    roles: tuple[str, ...]
    permissions: tuple[str, ...] = ()
    tenant_id: Identifier | None = None
    token_issuer: Identifier
    token_audience: tuple[str, ...]
    expires_at: UTCTimestamp
    request_id: Identifier
    session_id: Identifier | None = None


class ServiceIdentity(Contract, frozen=True):
    service_id: Identifier


# 动作、资源类型和资源 ID 共同标识一次操作，例如读取某门课程。同名 ID 可能属于不同资源类型。
class DelegatedOperation(Contract, frozen=True):
    action: Identifier
    resource_type: Identifier
    resource_id: Identifier


class VerifiedDelegation(Contract, frozen=True):
    """验证器已核实的调用服务、用户及本次委托范围。"""

    service: ServiceIdentity
    principal: VerifiedUserContext
    operation: DelegatedOperation
