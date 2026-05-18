from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from common.models.response import UserResponse
from services.adapt.gateway import state as gateway_state
from services.adapt.gateway import mooc_store
from services.adapt.gateway.main import router
from services.base.auth.main import get_current_user


def _build_client(monkeypatch):
    sandbox_dir = Path(__file__).resolve().parent / "_tmp_mooc_sync" / uuid4().hex
    sandbox_dir.mkdir(parents=True, exist_ok=True)
    state_file = sandbox_dir / "platforms.json"
    monkeypatch.setattr(gateway_state, "PLATFORM_STATE_FILE", state_file)
    monkeypatch.setenv("ADAPT_GATEWAY_DATA_DIR", str(sandbox_dir))
    monkeypatch.setattr(mooc_store, "MOOC_SNAPSHOT_FILE", sandbox_dir / "mooc_snapshot.json")
    monkeypatch.setattr(mooc_store, "_DATA_DIR", sandbox_dir)
    monkeypatch.setattr(mooc_store, "_CREDS_DIR", sandbox_dir / "mooc_creds")
    monkeypatch.setattr(mooc_store, "_SNAPSHOTS_DIR", sandbox_dir / "mooc_snapshots")
    monkeypatch.setattr(mooc_store, "_SESSIONS_DIR", sandbox_dir / "mooc_sessions")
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
    return TestClient(app)


def test_mooc_sync_and_summary_routes(monkeypatch):
    client = _build_client(monkeypatch)

    save_response = client.post(
        "/adapt/gateway/config/mooc",
        json={
            "platform": "mooc",
            "mode": "open",
            "api_key": "mooc-app-id",
            "api_secret": "mooc-app-secret",
            "base_url": "https://www.icourse163.org",
            "school_id": "cqu",
            "username": "teacher@example.com",
            "password": "mooc-secret",
            "enabled": True,
        },
    )
    assert save_response.status_code == 200

    async def fake_scrape_mooc_snapshot(username: str, password: str):
        assert username == "teacher@example.com"
        assert password == "mooc-secret"
        return {
            "courses": [
                {"course_id": 1001, "course_name": "高等数学", "term_id": 2001, "launch_url": "https://example.com/math"},
                {"course_id": 1002, "course_name": "大学英语", "term_id": 2002, "launch_url": "https://example.com/english"},
            ],
            "learning_progress": [
                {"course_id": 1001, "course_name": "高等数学", "term_id": 2001, "progress": 76},
                {"course_id": 1002, "course_name": "大学英语", "term_id": 2002, "progress": 64},
            ],
            "scores": [
                {"term_id": 2001, "term_score": 88},
                {"term_id": 2002, "term_score": 84},
            ],
            "synced_login_id": "teacher@example.com",
            "synced_open_uid": "open-user-1",
            "teacher_stats": {
                "courseCount": 2,
                "studentCountPosition": 12,
                "moocCourseCount": 2,
            },
        }

    monkeypatch.setattr(
        "services.adapt.gateway.main.scrape_mooc_snapshot",
        fake_scrape_mooc_snapshot,
    )

    sync_response = client.post("/adapt/gateway/mooc/sync")
    assert sync_response.status_code == 200
    assert sync_response.json()["data"]["course_count"] == 2

    summary_response = client.get("/adapt/gateway/mooc/summary")
    assert summary_response.status_code == 200
    payload = summary_response.json()["data"]
    assert payload["course_count"] == 2
    assert payload["courses"][0]["course_name"] == "高等数学"
    assert payload["courses"][0]["progress"] == 76
    assert payload["courses"][0]["score"] == 88
    assert payload["average_progress"] == 70
    assert payload["average_score"] == 86
    assert payload["synced_login_id"] == "teacher@example.com"
    assert payload["synced_open_uid"] == "open-user-1"


def test_mooc_config_readback_marks_credentials_connected(monkeypatch):
    client = _build_client(monkeypatch)

    save_response = client.post(
        "/adapt/gateway/config/mooc",
        json={
            "platform": "mooc",
            "mode": "scrape",
            "username": "19034679262",
            "password": "Dingyu123",
            "enabled": True,
        },
    )
    assert save_response.status_code == 200

    config_response = client.get("/adapt/gateway/config/mooc")
    assert config_response.status_code == 200
    payload = config_response.json()["data"]
    assert payload["username"] == "19034679262"
    assert payload["has_credentials"] is True
    assert payload["connected"] is True


def test_mooc_sync_accepts_payload_credentials_and_persists_them(monkeypatch):
    client = _build_client(monkeypatch)

    async def fake_scrape_mooc_snapshot(username: str, password: str):
        assert username == "19034679262"
        assert password == "Dingyu123"
        return {
            "courses": [
                {"course_id": 3001, "course_name": "离散数学", "term_id": 5001, "launch_url": "https://example.com/discrete"},
            ],
            "learning_progress": [
                {"course_id": 3001, "course_name": "离散数学", "term_id": 5001, "progress": 91},
            ],
            "scores": [
                {"term_id": 5001, "term_score": 93},
            ],
            "synced_login_id": username,
            "synced_open_uid": "open-user-190",
            "teacher_stats": {},
        }

    monkeypatch.setattr(
        "services.adapt.gateway.main.scrape_mooc_snapshot",
        fake_scrape_mooc_snapshot,
    )

    sync_response = client.post(
        "/adapt/gateway/mooc/sync",
        json={
            "username": "19034679262",
            "password": "Dingyu123",
        },
    )
    assert sync_response.status_code == 200
    assert sync_response.json()["data"]["course_count"] == 1

    config_response = client.get("/adapt/gateway/config/mooc")
    assert config_response.status_code == 200
    config_payload = config_response.json()["data"]
    assert config_payload["username"] == "19034679262"
    assert config_payload["has_credentials"] is True

    summary_response = client.get("/adapt/gateway/mooc/summary")
    assert summary_response.status_code == 200
    summary_payload = summary_response.json()["data"]
    assert summary_payload["synced_login_id"] == "19034679262"
    assert summary_payload["courses"][0]["course_name"] == "离散数学"


def test_mooc_config_readback_exposes_saved_session(monkeypatch):
    client = _build_client(monkeypatch)
    mooc_store.save_mooc_session("teacher-1", {"cookies": [{"name": "NTESSTUDYSI", "value": "token"}]})

    response = client.get("/adapt/gateway/config/mooc")
    assert response.status_code == 200
    payload = response.json()["data"]
    assert payload["has_session"] is True
    assert payload["connected"] is True


def test_mooc_sync_prefers_saved_session(monkeypatch):
    client = _build_client(monkeypatch)
    mooc_store.save_mooc_session("teacher-1", {"cookies": [{"name": "NTESSTUDYSI", "value": "token"}]})

    async def fake_scrape_mooc_snapshot_with_session(session_payload: dict):
        assert session_payload["cookies"][0]["name"] == "NTESSTUDYSI"
        return {
            "courses": [
                {"course_id": 4001, "course_name": "数据库系统", "term_id": 6001, "launch_url": "https://example.com/db"},
            ],
            "learning_progress": [
                {"course_id": 4001, "course_name": "数据库系统", "term_id": 6001, "progress": 87},
            ],
            "scores": [
                {"term_id": 6001, "term_score": 90},
            ],
            "synced_login_id": "session-user",
            "synced_open_uid": "open-user-session",
            "teacher_stats": {},
        }

    async def fail_browser_login(*args, **kwargs):
        raise AssertionError("browser login should not run when session is already bound")

    monkeypatch.setattr(
        "services.adapt.gateway.main.scrape_mooc_snapshot_with_session",
        fake_scrape_mooc_snapshot_with_session,
    )
    monkeypatch.setattr(
        "services.adapt.gateway.main.login_mooc_browser_session",
        fail_browser_login,
        raising=False,
    )

    response = client.post("/adapt/gateway/mooc/sync", json={})
    assert response.status_code == 200
    payload = response.json()["data"]
    assert payload["course_count"] == 1
    assert payload["synced_login_id"] == "session-user"


def test_mooc_qr_session_binds_persistent_session(monkeypatch):
    client = _build_client(monkeypatch)

    async def fake_create_mooc_qr_login_session():
        return {
            "session_id": "mooc-qr-1",
            "poll_key": "poll-key-1",
            "qr_url": "https://example.com/mooc-qr.png",
            "qr_data_url": "data:image/png;base64,ZmFrZQ==",
            "cookies": [{"name": "EDUWEBDEVICE", "value": "device-cookie"}],
            "expires_at": "2026-04-16T08:00:00+00:00",
        }

    async def fake_poll_mooc_qr_login_session(session_payload: dict):
        assert session_payload["poll_key"] == "poll-key-1"
        return {
            "state": "confirmed",
            "cookies": [{"name": "NTESSTUDYSI", "value": "session-cookie"}],
        }

    async def fake_scrape_mooc_snapshot_with_session(session_payload: dict):
        assert session_payload["cookies"][0]["name"] == "NTESSTUDYSI"
        return {
            "courses": [
                {"course_id": 5001, "course_name": "计算机网络", "term_id": 7001, "launch_url": "https://example.com/network"},
            ],
            "learning_progress": [
                {"course_id": 5001, "course_name": "计算机网络", "term_id": 7001, "progress": 82},
            ],
            "scores": [
                {"term_id": 7001, "term_score": 86},
            ],
            "synced_login_id": "scan-user",
            "synced_open_uid": "open-user-scan",
            "teacher_stats": {},
        }

    monkeypatch.setattr(
        "services.adapt.gateway.main.create_mooc_qr_login_session",
        fake_create_mooc_qr_login_session,
        raising=False,
    )
    monkeypatch.setattr(
        "services.adapt.gateway.main.poll_mooc_qr_login_session",
        fake_poll_mooc_qr_login_session,
        raising=False,
    )
    monkeypatch.setattr(
        "services.adapt.gateway.main.scrape_mooc_snapshot_with_session",
        fake_scrape_mooc_snapshot_with_session,
        raising=False,
    )

    start_response = client.post("/adapt/gateway/mooc/qr/start")
    assert start_response.status_code == 200
    assert start_response.json()["data"]["session_id"] == "mooc-qr-1"
    assert start_response.json()["data"]["qr_data_url"].startswith("data:image/png;base64,")

    status_response = client.get("/adapt/gateway/mooc/qr/status/mooc-qr-1")
    assert status_response.status_code == 200
    payload = status_response.json()["data"]
    assert payload["state"] == "confirmed"
    assert payload["course_count"] == 1

    config_response = client.get("/adapt/gateway/config/mooc")
    assert config_response.status_code == 200
    config_payload = config_response.json()["data"]
    assert config_payload["has_session"] is True
    assert config_payload["connected"] is True
