from fastapi import FastAPI
from fastapi.testclient import TestClient

from services.adapt.gateway.main import router


def test_login_exchange_returns_tokens_when_identity_already_bound(monkeypatch):
    app = FastAPI()
    app.include_router(router)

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

    async def fake_exchange_auth_code_for_user_identity(**kwargs):
        return {
            "union_id": "union-1",
            "open_id": "open-1",
            "nick": "张老师",
        }

    async def fake_build_tokens(user_id):
        return {
            "access_token": "access-token",
            "refresh_token": "refresh-token",
            "token_type": "Bearer",
        }

    monkeypatch.setattr(
        "services.adapt.gateway.main.exchange_auth_code_for_user_identity",
        fake_exchange_auth_code_for_user_identity,
    )
    monkeypatch.setattr("services.adapt.gateway.main.get_platform_user_by_union_id", lambda union_id: "user-1")
    monkeypatch.setattr(
        "services.adapt.gateway.main.get_bound_identity_for_user",
        lambda user_id: {"platform_user_id": "user-1", "union_id": "union-1"},
    )
    monkeypatch.setattr(
        "services.adapt.gateway.main._build_platform_tokens_for_user",
        fake_build_tokens,
    )

    client = TestClient(app)
    response = client.post("/adapt/gateway/dingtalk/app/login/exchange", json={"code": "auth-code"})

    assert response.status_code == 200
    payload = response.json()["data"]
    assert payload["binding_required"] is False
    assert payload["platform_tokens"]["access_token"] == "access-token"


def test_login_exchange_returns_binding_required_when_unbound(monkeypatch):
    app = FastAPI()
    app.include_router(router)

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

    async def fake_exchange_auth_code_for_user_identity(**kwargs):
        return {
            "union_id": "union-1",
            "open_id": "open-1",
            "nick": "张老师",
        }

    monkeypatch.setattr(
        "services.adapt.gateway.main.exchange_auth_code_for_user_identity",
        fake_exchange_auth_code_for_user_identity,
    )
    monkeypatch.setattr("services.adapt.gateway.main.get_platform_user_by_union_id", lambda union_id: None)

    client = TestClient(app)
    response = client.post("/adapt/gateway/dingtalk/app/login/exchange", json={"code": "auth-code"})

    assert response.status_code == 200
    payload = response.json()["data"]
    assert payload["binding_required"] is True
    assert payload["identity"]["union_id"] == "union-1"
