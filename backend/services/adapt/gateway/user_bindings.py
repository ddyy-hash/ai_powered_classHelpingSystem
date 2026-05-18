from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from services.adapt.gateway.state import (
    DEFAULT_DINGTALK_NOTIFICATION_EVENTS,
    DEFAULT_DINGTALK_RETRY_POLICY,
    get_platform_snapshot,
)
from services.adapt.gateway.templates import DEFAULT_DINGTALK_TEMPLATES
from services.base.model_credentials.crypto import decrypt_api_key, encrypt_api_key, mask_api_key


DINGTALK_USER_BINDINGS_FILE = Path(__file__).resolve().parent / "data" / "dingtalk_user_bindings.json"
SENSITIVE_FIELDS = {
    "webhook_url",
    "sign_secret",
    "app_key",
    "app_secret",
    "event_token",
    "aes_key",
}


def _load_state() -> dict[str, Any]:
    DINGTALK_USER_BINDINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not DINGTALK_USER_BINDINGS_FILE.exists():
        return {"bindings": {}}

    try:
        return json.loads(DINGTALK_USER_BINDINGS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"bindings": {}}


def _save_state(state: dict[str, Any]) -> None:
    DINGTALK_USER_BINDINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    DINGTALK_USER_BINDINGS_FILE.write_text(
        json.dumps(state, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _clone_templates(value: dict[str, Any] | None = None) -> dict[str, dict[str, str]]:
    templates = {
        key: {
            "title": str(template.get("title", "")),
            "text": str(template.get("text", "")),
        }
        for key, template in DEFAULT_DINGTALK_TEMPLATES.items()
    }

    for key, template in (value or {}).items():
        if not isinstance(template, dict):
            continue
        templates[key] = {
            "title": str(template.get("title", templates.get(key, {}).get("title", ""))),
            "text": str(template.get("text", templates.get(key, {}).get("text", ""))),
        }

    return templates


def _normalize_retry_policy(value: dict[str, Any] | None = None) -> dict[str, Any]:
    retry_policy = value or {}
    try:
        max_attempts = int(retry_policy.get("max_attempts", DEFAULT_DINGTALK_RETRY_POLICY["max_attempts"]))
    except (TypeError, ValueError):
        max_attempts = DEFAULT_DINGTALK_RETRY_POLICY["max_attempts"]

    try:
        base_delay_seconds = float(
            retry_policy.get(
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


def _normalize_event_list(values: list[str] | None = None) -> list[str]:
    if not isinstance(values, list):
        return list(DEFAULT_DINGTALK_NOTIFICATION_EVENTS)

    normalized: list[str] = []
    for item in values:
        value = str(item or "").strip()
        if value and value not in normalized:
            normalized.append(value)
    return normalized or list(DEFAULT_DINGTALK_NOTIFICATION_EVENTS)


def _default_binding(user_id: str) -> dict[str, Any]:
    return {
        "user_id": user_id,
        "mode": "robot",
        "keyword": "",
        "notification_events": list(DEFAULT_DINGTALK_NOTIFICATION_EVENTS),
        "message_templates": _clone_templates(),
        "retry_policy": dict(DEFAULT_DINGTALK_RETRY_POLICY),
        "corp_id": "",
        "agent_id": "",
        "callback_url": "",
        "enabled": True,
        "connected": False,
    }


def _binding_has_value(record: dict[str, Any], field: str) -> bool:
    return bool(record.get(f"{field}_encrypted") or record.get(field))


def _mask_value(value: str | None) -> str:
    return mask_api_key(value)


def _encrypt_if_present(value: str | None) -> tuple[str | None, str]:
    raw = (value or "").strip()
    if not raw:
        return None, ""
    return encrypt_api_key(raw), _mask_value(raw)


def _decrypt_if_present(value: str | None) -> str:
    if not value:
        return ""
    return decrypt_api_key(value)


def _serialize_binding_record(record: dict[str, Any] | None, *, source: str = "none", user_id: str) -> dict[str, Any]:
    if record is None:
        base = _default_binding(user_id)
        return {
            **base,
            "source": source,
            "webhook_url": "",
            "sign_secret": "",
            "app_key": "",
            "app_secret": "",
            "event_token": "",
            "aes_key": "",
            "masked_webhook_url": "",
            "masked_sign_secret": "",
            "masked_app_key": "",
            "masked_app_secret": "",
            "masked_event_token": "",
            "masked_aes_key": "",
            "has_webhook_url": False,
            "has_sign_secret": False,
            "has_app_key": False,
            "has_app_secret": False,
            "has_event_token": False,
            "has_aes_key": False,
            "updated_at": None,
            "updated_by": None,
        }

    mode = record.get("mode") or "robot"
    enabled = bool(record.get("enabled", True))
    connected = bool(
        enabled
        and (
            (mode == "robot" and _binding_has_value(record, "webhook_url"))
            or (mode == "app" and _binding_has_value(record, "app_key") and record.get("corp_id") and record.get("agent_id"))
        )
    )

    return {
        "user_id": user_id,
        "mode": mode,
        "keyword": record.get("keyword", ""),
        "notification_events": _normalize_event_list(record.get("notification_events")),
        "message_templates": _clone_templates(record.get("message_templates")),
        "retry_policy": _normalize_retry_policy(record.get("retry_policy")),
        "corp_id": record.get("corp_id", ""),
        "agent_id": record.get("agent_id", ""),
        "callback_url": record.get("callback_url", ""),
        "enabled": enabled,
        "connected": connected,
        "source": source,
        "webhook_url": "",
        "sign_secret": "",
        "app_key": "",
        "app_secret": "",
        "event_token": "",
        "aes_key": "",
        "masked_webhook_url": record.get("webhook_url_masked", ""),
        "masked_sign_secret": record.get("sign_secret_masked", ""),
        "masked_app_key": record.get("app_key_masked", ""),
        "masked_app_secret": record.get("app_secret_masked", ""),
        "masked_event_token": record.get("event_token_masked", ""),
        "masked_aes_key": record.get("aes_key_masked", ""),
        "has_webhook_url": _binding_has_value(record, "webhook_url"),
        "has_sign_secret": _binding_has_value(record, "sign_secret"),
        "has_app_key": _binding_has_value(record, "app_key"),
        "has_app_secret": _binding_has_value(record, "app_secret"),
        "has_event_token": _binding_has_value(record, "event_token"),
        "has_aes_key": _binding_has_value(record, "aes_key"),
        "updated_at": record.get("updated_at"),
        "updated_by": record.get("updated_by"),
    }


def _build_runtime_from_record(record: dict[str, Any], *, source: str, user_id: str | None) -> dict[str, Any]:
    mode = record.get("mode") or "robot"
    runtime = {
        "user_id": user_id,
        "source": source,
        "mode": mode,
        "keyword": record.get("keyword", ""),
        "notification_events": _normalize_event_list(record.get("notification_events")),
        "message_templates": _clone_templates(record.get("message_templates")),
        "retry_policy": _normalize_retry_policy(record.get("retry_policy")),
        "corp_id": record.get("corp_id", ""),
        "agent_id": record.get("agent_id", ""),
        "callback_url": record.get("callback_url", ""),
        "enabled": bool(record.get("enabled", True)),
        "webhook_url": _decrypt_if_present(record.get("webhook_url_encrypted")) or str(record.get("webhook_url", "") or ""),
        "sign_secret": _decrypt_if_present(record.get("sign_secret_encrypted")) or str(record.get("sign_secret", "") or ""),
        "app_key": _decrypt_if_present(record.get("app_key_encrypted")) or str(record.get("app_key", "") or ""),
        "app_secret": _decrypt_if_present(record.get("app_secret_encrypted")) or str(record.get("app_secret", "") or ""),
        "event_token": _decrypt_if_present(record.get("event_token_encrypted")) or str(record.get("event_token", "") or ""),
        "aes_key": _decrypt_if_present(record.get("aes_key_encrypted")) or str(record.get("aes_key", "") or ""),
        "updated_at": record.get("updated_at"),
        "updated_by": record.get("updated_by"),
    }
    runtime["connected"] = bool(
        runtime["enabled"]
        and (
            (mode == "robot" and runtime["webhook_url"])
            or (mode == "app" and runtime["app_key"] and runtime["corp_id"] and runtime["agent_id"])
        )
    )
    return runtime


def _get_user_record(user_id: str) -> dict[str, Any] | None:
    state = _load_state()
    return state.get("bindings", {}).get(user_id)


def get_user_dingtalk_binding_snapshot(user_id: str) -> dict[str, Any]:
    record = _get_user_record(user_id)
    if record is not None:
        return _serialize_binding_record(record, source="user", user_id=user_id)

    system_snapshot = get_platform_snapshot("dingtalk")
    if system_snapshot.get("connected") or system_snapshot.get("webhook_url") or system_snapshot.get("app_key"):
        system_record = {
            "mode": system_snapshot.get("mode", "robot"),
            "keyword": system_snapshot.get("keyword", ""),
            "notification_events": system_snapshot.get("notification_events", []),
            "message_templates": system_snapshot.get("message_templates", {}),
            "retry_policy": system_snapshot.get("retry_policy", {}),
            "corp_id": system_snapshot.get("corp_id", ""),
            "agent_id": system_snapshot.get("agent_id", ""),
            "callback_url": system_snapshot.get("callback_url", ""),
            "enabled": system_snapshot.get("enabled", True),
            "webhook_url_masked": _mask_value(system_snapshot.get("webhook_url")),
            "sign_secret_masked": _mask_value(system_snapshot.get("sign_secret")),
            "app_key_masked": _mask_value(system_snapshot.get("app_key")),
            "app_secret_masked": _mask_value(system_snapshot.get("app_secret")),
            "event_token_masked": _mask_value(system_snapshot.get("event_token")),
            "aes_key_masked": _mask_value(system_snapshot.get("aes_key")),
            "webhook_url": system_snapshot.get("webhook_url"),
            "sign_secret": system_snapshot.get("sign_secret"),
            "app_key": system_snapshot.get("app_key"),
            "app_secret": system_snapshot.get("app_secret"),
            "event_token": system_snapshot.get("event_token"),
            "aes_key": system_snapshot.get("aes_key"),
            "updated_at": system_snapshot.get("updated_at"),
            "updated_by": "system",
        }
        return _serialize_binding_record(system_record, source="system", user_id=user_id)

    return _serialize_binding_record(None, source="none", user_id=user_id)


def resolve_dingtalk_runtime_config(user_id: str | None = None) -> dict[str, Any] | None:
    if user_id:
        record = _get_user_record(user_id)
        if record is not None:
            return _build_runtime_from_record(record, source="user", user_id=user_id)

    system_snapshot = get_platform_snapshot("dingtalk")
    if system_snapshot.get("connected") or system_snapshot.get("webhook_url") or system_snapshot.get("app_key"):
        return _build_runtime_from_record(system_snapshot, source="system", user_id=user_id)

    return None


def upsert_user_dingtalk_binding(*, user_id: str, actor_user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    state = _load_state()
    bindings = state.setdefault("bindings", {})
    existing = bindings.get(user_id, {})
    current = _default_binding(user_id)
    current.update(existing)

    mode = str(payload.get("mode") or current.get("mode") or "robot").strip().lower()
    if mode not in {"robot", "app"}:
        mode = "robot"

    updated = {
        **current,
        "user_id": user_id,
        "mode": mode,
        "keyword": str(payload.get("keyword", current.get("keyword", "")) or "").strip(),
        "notification_events": _normalize_event_list(payload.get("notification_events", current.get("notification_events"))),
        "message_templates": _clone_templates(payload.get("message_templates", current.get("message_templates"))),
        "retry_policy": _normalize_retry_policy(payload.get("retry_policy", current.get("retry_policy"))),
        "corp_id": str(payload.get("corp_id", current.get("corp_id", "")) or "").strip(),
        "agent_id": str(payload.get("agent_id", current.get("agent_id", "")) or "").strip(),
        "callback_url": str(payload.get("callback_url", current.get("callback_url", "")) or "").strip(),
        "enabled": bool(payload.get("enabled", current.get("enabled", True))),
        "updated_at": datetime.now(UTC).isoformat(),
        "updated_by": actor_user_id,
    }

    for field in SENSITIVE_FIELDS:
        incoming_value = payload.get(field, None)
        if incoming_value is None:
            updated[f"{field}_encrypted"] = current.get(f"{field}_encrypted")
            updated[f"{field}_masked"] = current.get(f"{field}_masked", "")
            continue

        encrypted, masked = _encrypt_if_present(str(incoming_value))
        if encrypted:
            updated[f"{field}_encrypted"] = encrypted
            updated[f"{field}_masked"] = masked
        else:
            updated[f"{field}_encrypted"] = current.get(f"{field}_encrypted")
            updated[f"{field}_masked"] = current.get(f"{field}_masked", "")

    runtime = _build_runtime_from_record(updated, source="user", user_id=user_id)
    if mode == "robot" and not runtime.get("webhook_url"):
        raise ValueError("Webhook URL is required for a new DingTalk robot binding")
    if mode == "app" and not runtime.get("app_key"):
        raise ValueError("AppKey is required for a new DingTalk app binding")
    if mode == "app" and not runtime.get("corp_id"):
        raise ValueError("CorpId is required for a new DingTalk app binding")

    updated["connected"] = runtime["connected"]
    bindings[user_id] = updated
    _save_state(state)
    return _serialize_binding_record(updated, source="user", user_id=user_id)


def delete_user_dingtalk_binding(user_id: str) -> None:
    state = _load_state()
    bindings = state.setdefault("bindings", {})
    if user_id not in bindings:
        raise KeyError("Binding not found")
    del bindings[user_id]
    _save_state(state)


def bootstrap_admin_dingtalk_binding(
    *,
    user_id: str,
    actor_user_id: str,
    role: str,
) -> dict[str, Any] | None:
    if role != "admin":
        return None

    if _get_user_record(user_id) is not None:
        return None

    system_runtime = resolve_dingtalk_runtime_config(None)
    if not system_runtime:
        return None

    if not system_runtime.get("connected"):
        return None

    return upsert_user_dingtalk_binding(
        user_id=user_id,
        actor_user_id=actor_user_id,
        payload={
            "mode": system_runtime.get("mode", "robot"),
            "webhook_url": system_runtime.get("webhook_url", ""),
            "sign_secret": system_runtime.get("sign_secret", ""),
            "keyword": system_runtime.get("keyword", ""),
            "notification_events": system_runtime.get("notification_events", []),
            "message_templates": system_runtime.get("message_templates", {}),
            "retry_policy": system_runtime.get("retry_policy", {}),
            "app_key": system_runtime.get("app_key", ""),
            "app_secret": system_runtime.get("app_secret", ""),
            "agent_id": system_runtime.get("agent_id", ""),
            "callback_url": system_runtime.get("callback_url", ""),
            "event_token": system_runtime.get("event_token", ""),
            "aes_key": system_runtime.get("aes_key", ""),
            "enabled": system_runtime.get("enabled", True),
        },
    )
