from fastapi import FastAPI
from fastapi.testclient import TestClient

from common.models.response import UserResponse
from services.adapt.gateway.main import router
from services.base.auth.main import get_current_user


def test_org_sync_route_returns_department_and_user_counts(monkeypatch):
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: UserResponse(
        id="admin-1",
        username="admin",
        email="admin@example.com",
        role="admin",
        status="active",
        roles=["admin"],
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

    async def fake_sync_dingtalk_departments_and_users(**kwargs):
        return {
            "departments": [{"dept_id": "1", "name": "高一数学组"}],
            "users": [{"userid": "u1", "name": "张老师"}],
        }

    monkeypatch.setattr(
        "services.adapt.gateway.main.sync_dingtalk_departments_and_users",
        fake_sync_dingtalk_departments_and_users,
    )
    monkeypatch.setattr(
        "services.adapt.gateway.main.save_org_snapshot",
        lambda **kwargs: {
            "departments": kwargs["departments"],
            "users": kwargs["users"],
            "updated_at": "2026-04-13T00:00:00+00:00",
        },
    )

    client = TestClient(app)
    response = client.post("/adapt/gateway/dingtalk/app/sync/org")

    assert response.status_code == 200
    payload = response.json()["data"]
    assert payload["department_count"] == 1
    assert payload["user_count"] == 1
