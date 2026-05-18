from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from services.adapt.gateway.state import configure_platform_state
from services.adapt.gateway.user_bindings import (
    get_user_dingtalk_binding_snapshot,
    resolve_dingtalk_runtime_config,
    upsert_user_dingtalk_binding,
)


def _sandbox_file() -> Path:
    sandbox_dir = Path(__file__).resolve().parent / "_tmp_dingtalk_bindings" / uuid4().hex
    sandbox_dir.mkdir(parents=True, exist_ok=True)
    return sandbox_dir / "dingtalk_user_bindings.json"


def test_upsert_user_binding_masks_sensitive_values(monkeypatch):
    binding_file = _sandbox_file()
    monkeypatch.setattr(
        "services.adapt.gateway.user_bindings.DINGTALK_USER_BINDINGS_FILE",
        binding_file,
    )

    result = upsert_user_dingtalk_binding(
        user_id="user-1",
        actor_user_id="admin-1",
        payload={
            "mode": "robot",
            "webhook_url": "https://oapi.dingtalk.com/robot/send?access_token=user-token",
            "sign_secret": "SEC-user-secret",
            "keyword": "",
            "enabled": True,
        },
    )

    assert result["source"] == "user"
    assert result["has_webhook_url"] is True
    assert result["has_sign_secret"] is True
    assert result["webhook_url"] == ""
    assert result["sign_secret"] == ""
    assert "user-token" not in result["masked_webhook_url"]
    assert result["masked_sign_secret"].startswith("SEC")


def test_resolve_runtime_prefers_user_binding_over_system_default(monkeypatch):
    binding_file = _sandbox_file()
    monkeypatch.setattr(
        "services.adapt.gateway.user_bindings.DINGTALK_USER_BINDINGS_FILE",
        binding_file,
    )

    configure_platform_state(
        "dingtalk",
        {
            "platform": "dingtalk",
            "mode": "robot",
            "webhook_url": "https://oapi.dingtalk.com/robot/send?access_token=system-token",
            "sign_secret": "SEC-system-secret",
            "enabled": True,
        },
    )

    upsert_user_dingtalk_binding(
        user_id="user-1",
        actor_user_id="admin-1",
        payload={
            "mode": "robot",
            "webhook_url": "https://oapi.dingtalk.com/robot/send?access_token=user-token",
            "sign_secret": "SEC-user-secret",
            "enabled": True,
        },
    )

    resolved = resolve_dingtalk_runtime_config(user_id="user-1")

    assert resolved["source"] == "user"
    assert resolved["webhook_url"].endswith("user-token")
    assert resolved["sign_secret"] == "SEC-user-secret"


def test_resolve_runtime_falls_back_to_system_default_when_user_binding_missing(monkeypatch):
    binding_file = _sandbox_file()
    monkeypatch.setattr(
        "services.adapt.gateway.user_bindings.DINGTALK_USER_BINDINGS_FILE",
        binding_file,
    )

    configure_platform_state(
        "dingtalk",
        {
            "platform": "dingtalk",
            "mode": "robot",
            "webhook_url": "https://oapi.dingtalk.com/robot/send?access_token=system-token",
            "sign_secret": "SEC-system-secret",
            "enabled": True,
        },
    )

    resolved = resolve_dingtalk_runtime_config(user_id="missing-user")

    assert resolved["source"] == "system"
    assert resolved["webhook_url"].endswith("system-token")


def test_snapshot_keeps_existing_sensitive_values_when_blank_update(monkeypatch):
    binding_file = _sandbox_file()
    monkeypatch.setattr(
        "services.adapt.gateway.user_bindings.DINGTALK_USER_BINDINGS_FILE",
        binding_file,
    )

    upsert_user_dingtalk_binding(
        user_id="user-1",
        actor_user_id="admin-1",
        payload={
            "mode": "robot",
            "webhook_url": "https://oapi.dingtalk.com/robot/send?access_token=user-token",
            "sign_secret": "SEC-user-secret",
            "keyword": "课堂助手",
            "enabled": True,
        },
    )

    upsert_user_dingtalk_binding(
        user_id="user-1",
        actor_user_id="admin-1",
        payload={
            "mode": "robot",
            "webhook_url": "",
            "sign_secret": "",
            "keyword": "",
            "enabled": True,
        },
    )

    snapshot = get_user_dingtalk_binding_snapshot("user-1")
    resolved = resolve_dingtalk_runtime_config(user_id="user-1")

    assert snapshot["has_webhook_url"] is True
    assert snapshot["has_sign_secret"] is True
    assert resolved["webhook_url"].endswith("user-token")
    assert resolved["sign_secret"] == "SEC-user-secret"
