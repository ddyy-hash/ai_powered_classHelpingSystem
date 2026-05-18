from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from common.models.response import UserResponse
from services.adapt.gateway import notifier as gateway_notifier
from services.adapt.gateway import state as gateway_state
from services.adapt.gateway.logs import append_delivery_log
from services.adapt.gateway.main import router
from services.base.auth.main import get_current_user


def _build_client(monkeypatch) -> tuple[TestClient, Path]:
    sandbox_dir = Path(__file__).resolve().parent / "_tmp_gateway_routes" / uuid4().hex
    sandbox_dir.mkdir(parents=True, exist_ok=True)

    state_file = sandbox_dir / "platforms.json"
    log_file = sandbox_dir / "dingtalk_logs.json"

    monkeypatch.setattr(gateway_state, "PLATFORM_STATE_FILE", state_file)
    monkeypatch.setattr(gateway_notifier, "DINGTALK_LOG_FILE", log_file)
    gateway_state.platform_configs.clear()

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: UserResponse(
        id="teacher-1",
        username="teacher01",
        email="teacher@example.com",
        role="teacher",
        status="active",
        roles=["teacher"],
        permissions=[],
    )
    return TestClient(app), log_file


def test_dingtalk_config_round_trips_advanced_fields(monkeypatch):
    client, _ = _build_client(monkeypatch)

    response = client.post(
        "/adapt/gateway/config/dingtalk",
        json={
            "platform": "dingtalk",
            "mode": "robot",
            "webhook_url": "https://oapi.dingtalk.com/robot/send?access_token=test-token",
            "sign_secret": "SECdemo",
            "keyword": "classroom",
            "notification_events": ["warning_summary", "homework_review_completed"],
            "retry_policy": {"max_attempts": 4, "base_delay_seconds": 2},
            "message_templates": {
                "warning_summary": {
                    "title": "Warning",
                    "text": "{{student}} needs attention",
                }
            },
            "enabled": True,
        },
    )

    assert response.status_code == 200

    snapshot = client.get("/adapt/gateway/config/dingtalk")

    assert snapshot.status_code == 200
    payload = snapshot.json()["data"]
    assert payload["mode"] == "robot"
    assert payload["connected"] is True
    assert payload["notification_events"] == ["warning_summary", "homework_review_completed"]
    assert payload["retry_policy"] == {"max_attempts": 4, "base_delay_seconds": 2}
    assert payload["message_templates"]["warning_summary"]["title"] == "Warning"


def test_dingtalk_logs_endpoint_returns_delivery_logs(monkeypatch):
    client, log_file = _build_client(monkeypatch)

    append_delivery_log(
        log_file,
        {
            "platform": "dingtalk",
            "event_type": "warning_summary",
            "success": True,
            "message": "ok",
            "attempts": 1,
        },
    )

    response = client.get("/adapt/gateway/logs/dingtalk")

    assert response.status_code == 200
    payload = response.json()["data"]
    assert payload["logs"][0]["event_type"] == "warning_summary"
    assert payload["logs"][0]["success"] is True


def test_dingtalk_enterprise_app_skeleton_endpoints(monkeypatch):
    client, _ = _build_client(monkeypatch)
    client.app.dependency_overrides[get_current_user] = lambda: UserResponse(
        id="admin-1",
        username="admin",
        email="admin@example.com",
        role="admin",
        status="active",
        roles=["admin"],
        permissions=[],
    )

    async def fake_sync_dingtalk_departments_and_users(**kwargs):
        return {
            "departments": [{"dept_id": "1", "name": "高一数学组"}],
            "users": [{"userid": "u1", "name": "张老师"}],
        }

    monkeypatch.setattr(
        "services.adapt.gateway.main.sync_dingtalk_departments_and_users",
        fake_sync_dingtalk_departments_and_users,
    )

    save_response = client.post(
        "/adapt/gateway/config/dingtalk",
        json={
            "platform": "dingtalk",
            "mode": "app",
            "app_key": "ding-app-key",
            "app_secret": "ding-app-secret",
            "corp_id": "ding-corp-id",
            "agent_id": "123456",
            "callback_url": "https://example.com/dingtalk/callback",
            "event_token": "event-token",
            "aes_key": "aes-key",
            "enabled": True,
        },
    )

    assert save_response.status_code == 200

    status_response = client.get("/adapt/gateway/dingtalk/app/status")
    assert status_response.status_code == 200
    assert status_response.json()["data"]["mode"] == "app"
    assert status_response.json()["data"]["connected"] is True

    auth_response = client.get(
        "/adapt/gateway/dingtalk/app/auth-url",
        params={"redirect_uri": "https://example.com/callback", "state": "demo-state"},
    )
    assert auth_response.status_code == 200
    assert "ding-app-key" in auth_response.json()["data"]["auth_url"]

    callback_response = client.post(
        "/adapt/gateway/dingtalk/app/callback/events",
        json={"challenge": "demo-challenge", "EventType": "check_url"},
    )
    assert callback_response.status_code == 200
    assert callback_response.json()["data"]["challenge"] == "demo-challenge"
    assert callback_response.json()["data"]["handled"] is True

    sync_response = client.post("/adapt/gateway/dingtalk/app/sync/org")
    assert sync_response.status_code == 200
    assert sync_response.json()["data"]["queued"] is False
    assert sync_response.json()["data"]["scope"] == "organization"
