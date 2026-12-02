"""仅在测试工厂挂载受保护的操作。凭据别名和授权表均为合成数据。"""

from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi import Request
from pydantic import SecretStr, ValidationError

from app.api.responses import platform_router, success
from app.contracts.common import Envelope
from app.contracts.identity import (
    DelegatedOperation, ServiceIdentity, VerifiedDelegation, VerifiedUserContext,
)
from app.core.exceptions import AuthenticationError, AuthorizationError
from app.core.logging import request_id_context
from app.core.security import require_authorized_user
from app.main import create_app
from tests.fakes.security import FakeIdentityVerifier, FakeResourceAuthorizer


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def delegation() -> VerifiedDelegation:
    return VerifiedDelegation(
        service=ServiceIdentity(service_id="demo-service"),
        principal=VerifiedUserContext(
            user_id="u", roles=("reader",), permissions=("read",), tenant_id="demo",
            token_issuer="test", token_audience=("python",),
            expires_at=datetime.now(UTC) + timedelta(hours=1), request_id="initial",
        ),
        operation=DelegatedOperation(action="read", resource_type="course", resource_id="c1"),
    )


def test_user_identity_is_immutable_and_serializable(delegation: VerifiedDelegation) -> None:
    user = delegation.principal
    assert VerifiedUserContext.model_validate_json(user.model_dump_json()) == user
    assert user.model_dump(mode="json")["tokenAudience"] == ["python"]
    assert user.roles == ("reader",) and isinstance(user.permissions, tuple)
    with pytest.raises(ValidationError):
        user.tenant_id = "other"
    with pytest.raises(ValidationError):
        delegation.operation.action = "write"


@pytest.mark.anyio
async def test_unconfigured_security_and_expired_delegations_are_denied(
    delegation: VerifiedDelegation,
) -> None:
    creds = {"service_credential": SecretStr("svc"), "delegation_credential": SecretStr("user")}
    target = delegation.operation
    with pytest.raises(AuthenticationError):
        await require_authorized_user(target, request_id="r", **creds)
    verifier = FakeIdentityVerifier({("svc", "user"): delegation})
    with pytest.raises(AuthorizationError):
        await require_authorized_user(target, request_id="r", verifier=verifier, **creds)
    expired = delegation.principal.model_copy(update={"expires_at": datetime.now(UTC)})
    verifier.credentials["svc", "user"] = delegation.model_copy(update={"principal": expired})
    with pytest.raises(AuthenticationError):
        await require_authorized_user(target, request_id="r", verifier=verifier, **creds)


@pytest.mark.anyio
async def test_only_verified_delegation_and_current_resource_grant_allow_read(
    delegation: VerifiedDelegation,
) -> None:
    grants = {("demo-service", "demo", "u", delegation.operation)}
    authorizer = FakeResourceAuthorizer(grants)
    verifier = FakeIdentityVerifier({("svc", "proof"): delegation})
    app = create_app()
    router = platform_router()
    reached_service: list[str] = []

    @router.post("/test/read", response_model=Envelope[dict[str, str]])
    async def read(target: DelegatedOperation, request: Request) -> Envelope[dict[str, str]]:
        service = request.headers.get("test-service")
        proof = request.headers.get("test-delegation")
        user = await require_authorized_user(
            target, request_id=request_id_context.get(), verifier=verifier, authorizer=authorizer,
            service_credential=SecretStr(service) if service else None,
            delegation_credential=SecretStr(proof) if proof else None,
        )
        reached_service.append(user.user_id)
        return success({"owner": user.user_id})

    app.include_router(router)
    target = delegation.operation.model_dump(mode="json")
    headers = {"test-service": "svc", "test-delegation": "proof"}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        for credentials, body, status in (
            ({}, target, 401), ({"test-service": "svc"}, target, 401),
            (headers | {"test-service": "another"}, target, 401),
            (headers, target | {"userId": "victim", "roles": ["admin"], "tenantId": "other"}, 422),
            (headers, target | {"action": "write"}, 403),
            (headers, target | {"resourceId": "c2"}, 403),
            (headers, target | {"resourceType": "class"}, 403),
            (headers, target, 200),
        ):
            response = await client.post("/test/read", headers=credentials, json=body)
            assert response.status_code == status
            assert response.json()["requestId"] == response.headers["x-request-id"]
        # 保持同一套有效凭据，仅撤回资源授权，检查下一次读取是否立即被拒绝。
        grants.clear()
        revoked = await client.post("/test/read", headers=headers, json=target)
        assert revoked.status_code == 403
    assert reached_service == ["u"]
