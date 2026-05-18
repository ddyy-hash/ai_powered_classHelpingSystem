from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


DINGTALK_IDENTITY_FILE = Path(__file__).resolve().parent / "data" / "dingtalk_app_identities.json"
DINGTALK_ORG_SNAPSHOT_FILE = Path(__file__).resolve().parent / "data" / "dingtalk_org_snapshot.json"
DINGTALK_CALLBACK_LOG_FILE = Path(__file__).resolve().parent / "data" / "dingtalk_callback_events.json"


def _load_json(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def bind_dingtalk_identity(
    *,
    union_id: str,
    open_id: str,
    platform_user_id: str,
    actor_user_id: str,
    profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    state = _load_json(DINGTALK_IDENTITY_FILE, {"bindings": []})
    bindings = state.setdefault("bindings", [])
    now = datetime.now(UTC).isoformat()

    # 保证一个钉钉身份只绑定一个平台用户，同时一个平台用户只绑定一个钉钉身份。
    bindings[:] = [
        item
        for item in bindings
        if item.get("union_id") != union_id and item.get("platform_user_id") != platform_user_id
    ]

    record = {
        "union_id": union_id,
        "open_id": open_id,
        "platform_user_id": platform_user_id,
        "profile": profile or {},
        "updated_at": now,
        "updated_by": actor_user_id,
    }
    bindings.append(record)
    _save_json(DINGTALK_IDENTITY_FILE, state)
    return record


def get_platform_user_by_union_id(union_id: str) -> str | None:
    state = _load_json(DINGTALK_IDENTITY_FILE, {"bindings": []})
    for item in state.get("bindings", []):
        if item.get("union_id") == union_id:
            return item.get("platform_user_id")
    return None


def get_bound_identity_for_user(platform_user_id: str) -> dict[str, Any] | None:
    state = _load_json(DINGTALK_IDENTITY_FILE, {"bindings": []})
    for item in state.get("bindings", []):
        if item.get("platform_user_id") == platform_user_id:
            return item
    return None


def list_identity_bindings() -> list[dict[str, Any]]:
    state = _load_json(DINGTALK_IDENTITY_FILE, {"bindings": []})
    return list(reversed(state.get("bindings", [])))


def save_org_snapshot(
    *,
    departments: list[dict[str, Any]],
    users: list[dict[str, Any]],
    actor_user_id: str,
) -> dict[str, Any]:
    snapshot = {
        "departments": departments,
        "users": users,
        "updated_at": datetime.now(UTC).isoformat(),
        "updated_by": actor_user_id,
    }
    _save_json(DINGTALK_ORG_SNAPSHOT_FILE, snapshot)
    return snapshot


def get_org_snapshot() -> dict[str, Any]:
    return _load_json(
        DINGTALK_ORG_SNAPSHOT_FILE,
        {"departments": [], "users": [], "updated_at": None, "updated_by": None},
    )


def append_callback_event_log(event_payload: dict[str, Any]) -> None:
    state = _load_json(DINGTALK_CALLBACK_LOG_FILE, {"items": []})
    items = state.setdefault("items", [])
    items.append(
        {
            **event_payload,
            "created_at": datetime.now(UTC).isoformat(),
        }
    )
    state["items"] = items[-200:]
    _save_json(DINGTALK_CALLBACK_LOG_FILE, state)


def list_callback_event_logs(limit: int = 50) -> list[dict[str, Any]]:
    state = _load_json(DINGTALK_CALLBACK_LOG_FILE, {"items": []})
    return list(reversed(state.get("items", [])))[:limit]
