from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from common.models.response import UserResponse
from services.adapt.gateway import state as gateway_state
from services.adapt.gateway.main import router
from services.base.auth.main import get_current_user


def _build_client(monkeypatch: object) -> TestClient:
    sandbox_dir = Path(__file__).resolve().parent / "_tmp_application_showcase" / uuid4().hex
    sandbox_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(gateway_state, "PLATFORM_STATE_FILE", sandbox_dir / "platforms.json")
    monkeypatch.setenv("ADAPT_GATEWAY_DATA_DIR", str(sandbox_dir))
    gateway_state.platform_configs.clear()

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: UserResponse(
        id="admin-1",
        username="平台管理员",
        email="admin@example.com",
        role="admin",
        status="active",
        roles=["admin"],
        permissions=[],
    )
    return TestClient(app)


def test_application_showcase_route_returns_real_case_payload(monkeypatch):
    client = _build_client(monkeypatch)

    async def fake_build_application_showcase_payload():
        return {
            "overview": {
                "teacher_count": 1,
                "course_count": 2,
                "class_count": 2,
                "student_count": 83,
                "homework_count": 16,
                "review_count": 12,
                "warning_count": 4,
                "exercise_count": 31,
            },
            "courses": [
                {
                    "teacher_name": "张老师",
                    "course_name": "面向对象程序设计（Java）",
                    "class_name": "23计算机1班",
                    "student_count": 48,
                    "homework_count": 10,
                    "review_count": 8,
                    "warning_count": 3,
                    "exercise_count": 20,
                    "chaoxing_connected": True,
                    "last_sync_at": "2026-04-15T10:00:00+00:00",
                },
                {
                    "teacher_name": "张老师",
                    "course_name": "计算机科学与技术专业导论",
                    "class_name": "24计算机创新班",
                    "student_count": 35,
                    "homework_count": 6,
                    "review_count": 4,
                    "warning_count": 1,
                    "exercise_count": 11,
                    "chaoxing_connected": True,
                    "last_sync_at": "2026-04-15T10:00:00+00:00",
                },
            ],
        }

    monkeypatch.setattr(
        "services.adapt.gateway.main.build_application_showcase_payload",
        fake_build_application_showcase_payload,
        raising=False,
    )

    response = client.get("/adapt/gateway/showcase/application")
    assert response.status_code == 200

    payload = response.json()["data"]
    assert payload["overview"]["teacher_count"] == 1
    assert payload["overview"]["course_count"] == 2
    assert payload["courses"][0]["teacher_name"] == "张老师"
    assert payload["courses"][0]["course_name"] == "面向对象程序设计（Java）"
    assert payload["courses"][0]["class_name"] == "23计算机1班"
    assert payload["courses"][0]["chaoxing_connected"] is True
