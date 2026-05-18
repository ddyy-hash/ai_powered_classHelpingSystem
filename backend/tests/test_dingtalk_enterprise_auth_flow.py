from fastapi import FastAPI
from fastapi.testclient import TestClient

from common.models.response import UserResponse
from services.adapt.gateway.main import router
from services.base.auth.main import get_current_user


def test_exchange_auth_code_binds_current_user_and_returns_platform_tokens(monkeypatch):
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: UserResponse(
        id="user-1",
        username="teacher",
        email="teacher@example.com",
        role="teacher",
        status="active",
        roles=["teacher"],
        permissions=[],
    )

    monkeypatch.setattr(
        "services.adapt.gateway.main._ensure_dingtalk_app_config",
        lambda: {
            "app_key": "ding-app-key",
            "app_secret": "ding-app-secret",
            "corp_id": "ding-corp-id",
            "mode": "app",
            "enabled": True,
        },
    )
    monkeypatch.setattr(
        "services.adapt.gateway.main.resolve_dingtalk_runtime_config",
        lambda user_id=None: {"mode": "app", "enabled": True, "app_key": "ding-app-key", "app_secret": "ding-app-secret", "corp_id": "ding-corp-id"},
    )
    async def fake_exchange_auth_code_for_user_identity(**kwargs):
        return {
            "union_id": "union-1",
            "open_id": "open-1",
            "nick": "张老师",
            "mobile": "13800000000",
        }

    monkeypatch.setattr(
        "services.adapt.gateway.main.exchange_auth_code_for_user_identity",
        fake_exchange_auth_code_for_user_identity,
    )
    monkeypatch.setattr(
        "services.adapt.gateway.main.bind_dingtalk_identity",
        lambda **kwargs: {
            "platform_user_id": "user-1",
            "union_id": "union-1",
            "open_id": "open-1",
            "profile": {"nick": "张老师"},
        },
    )
    async def fake_build_platform_tokens_for_user(user_id):
        return {
            "access_token": "access-token",
            "refresh_token": "refresh-token",
            "token_type": "Bearer",
        }

    monkeypatch.setattr(
        "services.adapt.gateway.main._build_platform_tokens_for_user",
        fake_build_platform_tokens_for_user,
    )

    client = TestClient(app)
    response = client.post("/adapt/gateway/dingtalk/app/auth/exchange", json={"code": "auth-code"})

    assert response.status_code == 200
    payload = response.json()["data"]
    assert payload["binding"]["union_id"] == "union-1"
    assert payload["platform_tokens"]["access_token"] == "access-token"
