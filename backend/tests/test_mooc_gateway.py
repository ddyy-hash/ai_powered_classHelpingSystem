import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from fastapi import FastAPI
from fastapi.testclient import TestClient

from services.adapt.gateway.main import router
from services.adapt.gateway import state as gateway_state


def _decrypt_login_value(aes_key: str, encrypted_value: str) -> dict:
    cipher = Cipher(algorithms.AES(aes_key.encode("utf-8")), modes.ECB())
    decryptor = cipher.decryptor()
    decrypted = decryptor.update(bytes.fromhex(encrypted_value)) + decryptor.finalize()
    pad = decrypted[-1]
    return json.loads(decrypted[:-pad].decode("utf-8"))


def test_mooc_config_round_trips_and_generates_launch_url(monkeypatch):
    sandbox_dir = Path(__file__).resolve().parent / "_tmp_mooc_gateway" / uuid4().hex
    sandbox_dir.mkdir(parents=True, exist_ok=True)
    state_file = sandbox_dir / "platforms.json"
    monkeypatch.setattr(gateway_state, "PLATFORM_STATE_FILE", state_file)
    gateway_state.platform_configs.clear()

    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)

    save_response = client.post(
        "/adapt/gateway/config/mooc",
        json={
            "platform": "mooc",
            "mode": "open",
            "api_key": "mooc-app-id",
            "api_secret": "mooc-app-secret",
            "base_url": "https://www.icourse163.org",
            "school_id": "cqu",
            "enabled": True,
        },
    )

    assert save_response.status_code == 200

    config_response = client.get("/adapt/gateway/config/mooc")
    assert config_response.status_code == 200
    assert config_response.json()["data"]["api_key"] == "mooc-app-id"
    assert config_response.json()["data"]["connected"] is True

    launch_response = client.get(
        "/adapt/gateway/mooc/launch-url",
        params={"course_id": "1001", "target": "course-home"},
    )
    assert launch_response.status_code == 200
    url = launch_response.json()["data"]["launch_url"]
    assert "1001" in url
    assert "course-home" in url


def test_mooc_generates_login_url(monkeypatch):
    sandbox_dir = Path(__file__).resolve().parent / "_tmp_mooc_gateway" / uuid4().hex
    sandbox_dir.mkdir(parents=True, exist_ok=True)
    state_file = sandbox_dir / "platforms.json"
    monkeypatch.setattr(gateway_state, "PLATFORM_STATE_FILE", state_file)
    gateway_state.platform_configs.clear()

    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)

    save_response = client.post(
        "/adapt/gateway/config/mooc",
        json={
            "platform": "mooc",
            "mode": "open",
            "api_key": "mooc-app-id",
            "api_secret": "mooc-app-secret",
            "aes_key": "00112233445566778899aabbccddeeff",
            "base_url": "https://www.icourse163.org",
            "enabled": True,
        },
    )

    assert save_response.status_code == 200

    response = client.get(
        "/adapt/gateway/mooc/login-url",
        params={
            "login_id": "teacher@example.com",
            "nick_name": "张老师",
            "real_name": "张老师",
            "school_name": "测试学院",
            "school_role": "teacher",
            "notify_url": "https://example.com/notify",
            "error_url": "https://example.com/error",
            "return_url": "https://example.com/dashboard",
        },
    )

    assert response.status_code == 200
    payload = response.json()["data"]
    assert "/api/account/login2site.do" in payload["login_url"]
    assert "appId=mooc-app-id" in payload["login_url"]

    parsed = urlparse(payload["login_url"])
    params = parse_qs(parsed.query)
    decrypted = _decrypt_login_value("00112233445566778899aabbccddeeff", params["value"][0])

    assert decrypted["appId"] == "mooc-app-id"
    assert decrypted["loginId"] == "teacher@example.com"
    assert decrypted["schoolName"] == "测试学院"
    assert decrypted["schoolRole"] == "teacher"
    assert decrypted["notifyUrl"] == "https://example.com/notify"
    assert decrypted["errorUrl"] == "https://example.com/error"
    assert decrypted["returnUrl"] == "https://example.com/dashboard"
    assert decrypted["timestamp"]
    assert decrypted["nonce"]
