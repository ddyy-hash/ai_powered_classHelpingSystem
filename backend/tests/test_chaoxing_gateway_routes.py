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
    sandbox_dir = Path(__file__).resolve().parent / "_tmp_chaoxing_gateway" / uuid4().hex
    sandbox_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(gateway_state, "PLATFORM_STATE_FILE", sandbox_dir / "platforms.json")
    monkeypatch.setenv("ADAPT_GATEWAY_DATA_DIR", str(sandbox_dir))
    gateway_state.platform_configs.clear()

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: UserResponse(
        id="teacher-1",
        username="张老师",
        email="teacher@example.com",
        role="teacher",
        status="active",
        roles=["teacher"],
        permissions=[],
    )
    return TestClient(app)


def test_chaoxing_account_bound_config_test_sync_and_summary(monkeypatch):
    client = _build_client(monkeypatch)

    async def fake_scrape_chaoxing_snapshot(username: str, password: str):
        assert username == "teacher01"
        assert password == "secret123"
        return {
            "account_name": "张老师",
            "display_name": "张老师",
            "school_name": "中国计量大学",
            "courses": [
                {
                    "course_id": "cx-course-1",
                    "class_id": "cx-class-1",
                    "course_name": "面向对象程序设计（Java）",
                    "class_name": "23计算机1班",
                    "teacher_name": "张老师",
                    "course_url": "https://example.com/course/1",
                },
                {
                    "course_id": "cx-course-2",
                    "class_id": "cx-class-2",
                    "course_name": "计算机科学与技术专业导论",
                    "class_name": "24计算机创新班",
                    "teacher_name": "张老师",
                    "course_url": "https://example.com/course/2",
                },
            ],
            "teacher_stats": {
                "course_count": 2,
                "class_count": 2,
                "student_count": 83,
            },
        }

    monkeypatch.setattr(
        "services.adapt.gateway.main.scrape_chaoxing_snapshot",
        fake_scrape_chaoxing_snapshot,
        raising=False,
    )

    save_response = client.post(
        "/adapt/gateway/config/chaoxing",
        json={
            "platform": "chaoxing",
            "mode": "scrape",
            "username": "teacher01",
            "password": "secret123",
            "enabled": True,
        },
    )
    assert save_response.status_code == 200

    config_response = client.get("/adapt/gateway/config/chaoxing")
    assert config_response.status_code == 200
    config_payload = config_response.json()["data"]
    assert config_payload["username"] == "teacher01"
    assert config_payload["has_credentials"] is True
    assert config_payload["connected"] is False
    assert config_payload["last_test_status"] == "not_tested"
    assert config_payload["sync_status"] == "idle"

    test_response = client.post("/adapt/gateway/chaoxing/test")
    assert test_response.status_code == 200
    test_payload = test_response.json()["data"]
    assert test_payload["connected"] is True
    assert test_payload["account_name"] == "张老师"
    assert test_payload["last_test_status"] == "success"

    sync_response = client.post("/adapt/gateway/chaoxing/sync")
    assert sync_response.status_code == 200
    sync_payload = sync_response.json()["data"]
    assert sync_payload["course_count"] == 2
    assert sync_payload["sync_status"] == "completed"

    summary_response = client.get("/adapt/gateway/chaoxing/summary")
    assert summary_response.status_code == 200
    summary_payload = summary_response.json()["data"]
    assert summary_payload["course_count"] == 2
    assert summary_payload["class_count"] == 2
    assert summary_payload["student_count"] == 83
    assert summary_payload["account_name"] == "张老师"
    assert summary_payload["courses"][0]["course_name"] == "面向对象程序设计（Java）"
    assert summary_payload["courses"][0]["class_name"] == "23计算机1班"
    assert summary_payload["courses"][0]["teacher_name"] == "张老师"


def test_chaoxing_test_route_records_failed_status(monkeypatch):
    client = _build_client(monkeypatch)

    async def fake_scrape_chaoxing_snapshot(username: str, password: str):
        raise ValueError("账号或密码错误")

    monkeypatch.setattr(
        "services.adapt.gateway.main.scrape_chaoxing_snapshot",
        fake_scrape_chaoxing_snapshot,
        raising=False,
    )

    save_response = client.post(
        "/adapt/gateway/config/chaoxing",
        json={
            "platform": "chaoxing",
            "mode": "scrape",
            "username": "teacher01",
            "password": "bad-password",
            "enabled": True,
        },
    )
    assert save_response.status_code == 200

    test_response = client.post("/adapt/gateway/chaoxing/test")
    assert test_response.status_code == 401

    config_response = client.get("/adapt/gateway/config/chaoxing")
    assert config_response.status_code == 200
    payload = config_response.json()["data"]
    assert payload["connected"] is False
    assert payload["last_test_status"] == "failed"
    assert payload["last_error"] == "账号或密码错误"


def test_chaoxing_qr_session_binds_persistent_session_and_reuses_it(monkeypatch):
    client = _build_client(monkeypatch)

    async def fake_create_chaoxing_qr_login_session(*, pcrefer: str | None = None):
        return {
            "session_id": "qr-session-1",
            "uuid": "uuid-1",
            "enc": "enc-1",
            "qr_url": "https://passport2.chaoxing.com/createqr?uuid=uuid-1",
            "qr_data_url": "data:image/png;base64,ZmFrZQ==",
            "cookies": [{"name": "JSESSIONID", "value": "cookie-1", "domain": ".chaoxing.com", "path": "/"}],
            "pcrefer": pcrefer or "https://v8.chaoxing.com/",
        }

    async def fake_poll_chaoxing_qr_login_session(session_payload: dict):
        assert session_payload["session_id"] == "qr-session-1"
        return {
            "state": "confirmed",
            "cookies": session_payload["cookies"],
            "raw": {"status": True},
        }

    async def fake_scrape_chaoxing_snapshot_with_session(session_payload: dict):
        assert session_payload["cookies"][0]["value"] == "cookie-1"
        return {
            "account_name": "张老师",
            "display_name": "张老师",
            "school_name": "中国计量大学",
            "courses": [
                {
                    "course_id": "cx-course-1",
                    "class_id": "cx-class-1",
                    "course_name": "面向对象程序设计（Java）",
                    "class_name": "23计算机1班",
                    "teacher_name": "张老师",
                    "student_count": 48,
                    "course_url": "https://example.com/course/1",
                }
            ],
            "teacher_stats": {"course_count": 1, "class_count": 1, "student_count": 48},
            "synced_username": "",
        }

    class _FakeQrImageResponse:
        def __init__(self):
            self.content = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
            self.headers = {"content-type": "image/jpeg"}

    class _FakeHttpxClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, _url, headers=None):
            return _FakeQrImageResponse()

    monkeypatch.setattr(
        "services.adapt.gateway.main.create_chaoxing_qr_login_session",
        fake_create_chaoxing_qr_login_session,
        raising=False,
    )
    monkeypatch.setattr(
        "services.adapt.gateway.main.poll_chaoxing_qr_login_session",
        fake_poll_chaoxing_qr_login_session,
        raising=False,
    )
    monkeypatch.setattr(
        "services.adapt.gateway.main.scrape_chaoxing_snapshot_with_session",
        fake_scrape_chaoxing_snapshot_with_session,
        raising=False,
    )
    monkeypatch.setattr(
        "services.adapt.gateway.main._httpx.AsyncClient",
        lambda *args, **kwargs: _FakeHttpxClient(),
        raising=False,
    )

    start_response = client.post("/adapt/gateway/chaoxing/qr/start")
    assert start_response.status_code == 200
    assert start_response.json()["data"]["session_id"] == "qr-session-1"
    assert start_response.json()["data"]["qr_data_url"].startswith("data:image/png;base64,")

    # The QR image endpoint is used directly by <img src>, so it must not require bearer auth.
    client.app.dependency_overrides.pop(get_current_user, None)
    image_response = client.get("/adapt/gateway/chaoxing/qr/image/qr-session-1")
    assert image_response.status_code == 200
    assert image_response.headers["content-type"].startswith("image/png")
    client.app.dependency_overrides[get_current_user] = lambda: UserResponse(
        id="teacher-1",
        username="寮犺€佸笀",
        email="teacher@example.com",
        role="teacher",
        status="active",
        roles=["teacher"],
        permissions=[],
    )

    status_response = client.get("/adapt/gateway/chaoxing/qr/status/qr-session-1")
    assert status_response.status_code == 200
    status_payload = status_response.json()["data"]
    assert status_payload["state"] == "confirmed"
    assert status_payload["connected"] is True
    assert status_payload["course_count"] == 1

    config_response = client.get("/adapt/gateway/config/chaoxing")
    assert config_response.status_code == 200
    config_payload = config_response.json()["data"]
    assert config_payload["auth_mode"] == "qr"
    assert config_payload["has_session"] is True
    assert config_payload["connected"] is True

    test_response = client.post("/adapt/gateway/chaoxing/test")
    assert test_response.status_code == 200
    test_payload = test_response.json()["data"]
    assert test_payload["connected"] is True
    assert test_payload["course_count"] == 1


def test_chaoxing_qr_start_rejects_external_pcrefer_and_falls_back_to_official_origin(monkeypatch):
    client = _build_client(monkeypatch)

    async def fake_create_chaoxing_qr_login_session(*, pcrefer: str | None = None):
        assert pcrefer == "https://v8.chaoxing.com/"
        return {
            "session_id": "qr-session-safe",
            "uuid": "uuid-safe",
            "enc": "enc-safe",
            "qr_url": "https://passport2.chaoxing.com/createqr?uuid=uuid-safe",
            "qr_data_url": "data:image/png;base64,ZmFrZQ==",
            "cookies": [],
            "pcrefer": pcrefer,
        }

    monkeypatch.setattr(
        "services.adapt.gateway.main.create_chaoxing_qr_login_session",
        fake_create_chaoxing_qr_login_session,
        raising=False,
    )

    response = client.post(
        "/adapt/gateway/chaoxing/qr/start",
        json={"pcrefer": "https://utopia.gift/integrations"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["session_id"] == "qr-session-safe"
