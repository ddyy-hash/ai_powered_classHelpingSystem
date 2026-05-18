from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from services.adapt.gateway.templates import DEFAULT_DINGTALK_TEMPLATES


PLATFORM_STATE_FILE = Path(__file__).resolve().parent / "data" / "platforms.json"

DEFAULT_DINGTALK_NOTIFICATION_EVENTS = [
    "warning_summary",
    "homework_review_completed",
]
DEFAULT_DINGTALK_RETRY_POLICY = {
    "max_attempts": 3,
    "base_delay_seconds": 1,
}


def _load_state() -> dict[str, Any]:
    PLATFORM_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not PLATFORM_STATE_FILE.exists():
        return {"configs": {}, "sync": {}}

    try:
        return json.loads(PLATFORM_STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"configs": {}, "sync": {}}


def _save_state(state: dict[str, Any]) -> None:
    PLATFORM_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    PLATFORM_STATE_FILE.write_text(
        json.dumps(state, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


platform_configs = _load_state().get("configs", {})


def _normalize_string(value: Any) -> str:
    return str(value or "").strip()


def _normalize_string_list(values: Any, default: list[str]) -> list[str]:
    if not isinstance(values, list):
        return list(default)

    normalized: list[str] = []
    for item in values:
        value = _normalize_string(item)
        if value and value not in normalized:
            normalized.append(value)

    return normalized or list(default)


def _normalize_retry_policy(value: Any) -> dict[str, Any]:
    policy = value if isinstance(value, dict) else {}

    try:
        max_attempts = int(policy.get("max_attempts", DEFAULT_DINGTALK_RETRY_POLICY["max_attempts"]))
    except (TypeError, ValueError):
        max_attempts = DEFAULT_DINGTALK_RETRY_POLICY["max_attempts"]

    try:
        base_delay_seconds = float(
            policy.get(
                "base_delay_seconds",
                DEFAULT_DINGTALK_RETRY_POLICY["base_delay_seconds"],
            )
        )
    except (TypeError, ValueError):
        base_delay_seconds = DEFAULT_DINGTALK_RETRY_POLICY["base_delay_seconds"]

    return {
        "max_attempts": max(1, max_attempts),
        "base_delay_seconds": max(0.0, base_delay_seconds),
    }


def _normalize_message_templates(value: Any) -> dict[str, dict[str, str]]:
    templates = value if isinstance(value, dict) else {}
    normalized = {
        name: {
            "title": str(template.get("title", "")),
            "text": str(template.get("text", "")),
        }
        for name, template in DEFAULT_DINGTALK_TEMPLATES.items()
    }

    for name, template in templates.items():
        if not isinstance(template, dict):
            continue

        base = normalized.get(name, {"title": "", "text": ""})
        normalized[name] = {
            "title": str(template.get("title", base["title"])),
            "text": str(template.get("text", base["text"])),
        }

    return normalized


def _default_platform_snapshot(platform: str) -> dict[str, Any]:
    if platform == "dingtalk":
        return {
            "platform": platform,
            "mode": "robot",
            "api_key": "",
            "api_secret": "",
            "webhook_url": "",
            "sign_secret": "",
            "keyword": "",
            "notification_events": list(DEFAULT_DINGTALK_NOTIFICATION_EVENTS),
            "message_templates": _normalize_message_templates({}),
            "retry_policy": dict(DEFAULT_DINGTALK_RETRY_POLICY),
            "app_key": "",
            "app_secret": "",
            "corp_id": "",
            "agent_id": "",
            "callback_url": "",
            "event_token": "",
            "aes_key": "",
            "enabled": True,
            "connected": False,
        }

    return {
        "platform": platform,
        "mode": "standard",
        "api_key": "",
        "api_secret": "",
        "aes_key": "",
        "base_url": "",
        "school_id": "",
        "school_name": "",
        "school_role": "",
        "notify_url": "",
        "error_url": "",
        "return_url": "",
        "enabled": False,
        "connected": False,
    }


def _normalize_platform_payload(platform: str, config: dict[str, Any]) -> dict[str, Any]:
    base = _default_platform_snapshot(platform)
    merged = {**base, **config, "platform": platform}
    mode = _normalize_string(merged.get("mode")) or base["mode"]
    enabled = bool(merged.get("enabled", True))

    if platform == "dingtalk":
        payload = {
            **base,
            **merged,
            "mode": "app" if mode == "app" else "robot",
            "webhook_url": _normalize_string(merged.get("webhook_url")),
            "sign_secret": _normalize_string(merged.get("sign_secret")),
            "keyword": _normalize_string(merged.get("keyword")),
            "notification_events": _normalize_string_list(
                merged.get("notification_events"),
                DEFAULT_DINGTALK_NOTIFICATION_EVENTS,
            ),
            "message_templates": _normalize_message_templates(merged.get("message_templates")),
            "retry_policy": _normalize_retry_policy(merged.get("retry_policy")),
            "app_key": _normalize_string(merged.get("app_key")),
            "app_secret": _normalize_string(merged.get("app_secret")),
            "corp_id": _normalize_string(merged.get("corp_id")),
            "agent_id": _normalize_string(merged.get("agent_id")),
            "callback_url": _normalize_string(merged.get("callback_url")),
            "event_token": _normalize_string(merged.get("event_token")),
            "aes_key": _normalize_string(merged.get("aes_key")),
            "enabled": enabled,
        }
        payload["connected"] = bool(
            enabled
            and (
                (
                    payload["mode"] == "robot"
                    and payload["webhook_url"]
                )
                or (
                    payload["mode"] == "app"
                    and payload["app_key"]
                    and payload["corp_id"]
                    and payload["agent_id"]
                )
            )
        )
    else:
        payload = {
            **base,
            **merged,
            "mode": mode or "standard",
            "api_key": _normalize_string(merged.get("api_key")),
            "api_secret": _normalize_string(merged.get("api_secret")),
            "aes_key": _normalize_string(merged.get("aes_key")),
            "base_url": _normalize_string(merged.get("base_url")),
            "school_id": _normalize_string(merged.get("school_id")),
            "school_name": _normalize_string(merged.get("school_name")),
            "school_role": _normalize_string(merged.get("school_role")),
            "notify_url": _normalize_string(merged.get("notify_url")),
            "error_url": _normalize_string(merged.get("error_url")),
            "return_url": _normalize_string(merged.get("return_url")),
            "enabled": enabled,
        }
        payload["connected"] = bool(
            merged.get("connected")
            or (enabled and payload["api_key"])
        )

    if merged.get("last_test_at"):
        payload["last_test_at"] = merged["last_test_at"]
    if merged.get("last_test_status"):
        payload["last_test_status"] = merged["last_test_status"]

    payload["updated_at"] = datetime.now(UTC).isoformat()
    return payload


def configure_platform_state(platform: str, config: dict[str, Any]) -> dict[str, Any]:
    state = _load_state()
    existing = state["configs"].get(platform, _default_platform_snapshot(platform))
    payload = _normalize_platform_payload(platform, {**existing, **config})
    state["configs"][platform] = payload
    _save_state(state)
    platform_configs.clear()
    platform_configs.update(state["configs"])
    return payload


def get_platform_snapshot(platform: str) -> dict[str, Any]:
    state = _load_state()
    config = state["configs"].get(platform, _default_platform_snapshot(platform))
    sync = state["sync"].get(platform, {})
    return {
        **config,
        "platform": platform,
        "last_sync": sync.get("last_sync"),
        "sync_status": sync.get("status", "idle"),
    }


def mark_platform_sync(platform: str) -> dict[str, Any]:
    state = _load_state()
    state["sync"][platform] = {
        "status": "completed",
        "last_sync": datetime.now(UTC).isoformat(),
    }
    _save_state(state)
    platform_configs.clear()
    platform_configs.update(state.get("configs", {}))
    return get_platform_snapshot(platform)
