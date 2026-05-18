from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from common.models.response import UserResponse
from services.adapt.gateway import user_bindings as binding_store
from services.adapt.gateway.main import router
from services.base.auth.main import get_current_user


def _build_client(monkeypatch, current_user: UserResponse) -> TestClient:
    sandbox_dir = Path(__file__).resolve().parent / "_tmp_dingtalk_binding_routes" / uuid4().hex
    sandbox_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(
        binding_store,
        "DINGTALK_USER_BINDINGS_FILE",
        sandbox_dir / "dingtalk_user_bindings.json",
    )
    monkeypatch.setattr(
        "services.adapt.gateway.main._ensure_binding_user_exists",
        lambda user_id: None,
    )

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: current_user
    return TestClient(app)


def test_admin_can_manage_other_users_dingtalk_binding(monkeypatch):
    client = _build_client(
        monkeypatch,
        UserResponse(
            id="admin-1",
            username="admin",
            email="admin@example.com",
            role="admin",
            status="active",
            roles=["admin"],
            permissions=[],
        ),
    )

    save_response = client.put(
        "/adapt/gateway/dingtalk/bindings/users/student-1",
        json={
            "mode": "robot",
            "webhook_url": "https://oapi.dingtalk.com/robot/send?access_token=student-token",
            "sign_secret": "SEC-student-secret",
            "enabled": True,
        },
    )

    assert save_response.status_code == 200
    assert save_response.json()["data"]["has_webhook_url"] is True
    assert save_response.json()["data"]["webhook_url"] == ""

    get_response = client.get("/adapt/gateway/dingtalk/bindings/users/student-1")

    assert get_response.status_code == 200
    payload = get_response.json()["data"]
    assert payload["source"] == "user"
    assert payload["has_sign_secret"] is True
    assert payload["sign_secret"] == ""


def test_regular_user_reads_own_binding_only(monkeypatch):
    client = _build_client(
        monkeypatch,
        UserResponse(
            id="user-1",
            username="student",
            email="student@example.com",
            role="student",
            status="active",
            roles=["student"],
            permissions=[],
        ),
    )

    save_response = client.put(
        "/adapt/gateway/dingtalk/bindings/me",
        json={
            "mode": "robot",
            "webhook_url": "https://oapi.dingtalk.com/robot/send?access_token=user-token",
            "sign_secret": "SEC-user-secret",
            "enabled": True,
        },
    )
    assert save_response.status_code == 200

    get_response = client.get("/adapt/gateway/dingtalk/bindings/me")
    assert get_response.status_code == 200
    assert get_response.json()["data"]["source"] == "user"
