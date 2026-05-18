from __future__ import annotations

import base64
import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import padding as sym_padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


def _gateway_data_dir() -> Path:
    override = os.environ.get("ADAPT_GATEWAY_DATA_DIR", "").strip()
    if override:
        path = Path(override)
    else:
        path = Path(__file__).resolve().parent / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _creds_dir() -> Path:
    path = _gateway_data_dir() / "chaoxing_creds"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _snapshots_dir() -> Path:
    path = _gateway_data_dir() / "chaoxing_snapshots"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _status_dir() -> Path:
    path = _gateway_data_dir() / "chaoxing_status"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _sessions_dir() -> Path:
    path = _gateway_data_dir() / "chaoxing_sessions"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _qr_sessions_dir() -> Path:
    path = _gateway_data_dir() / "chaoxing_qr_sessions"
    path.mkdir(parents=True, exist_ok=True)
    return path


_EMPTY_SNAPSHOT: dict[str, Any] = {
    "account_name": "",
    "display_name": "",
    "school_name": "",
    "courses": [],
    "homework": [],
    "teacher_stats": {},
    "synced_username": "",
    "updated_at": None,
}

_EMPTY_STATUS: dict[str, Any] = {
    "connected": False,
    "last_test_at": None,
    "last_test_status": "not_tested",
    "last_error": "",
    "sync_status": "idle",
    "last_sync_at": None,
    "account_name": "",
    "display_name": "",
    "school_name": "",
    "bound_username": "",
    "auth_mode": "none",
}


def _get_aes_key() -> bytes:
    secret = os.environ.get("SECRET_KEY", "default-insecure-key-change-me")
    return hashlib.sha256(secret.encode("utf-8")).digest()


def _encrypt(plaintext: str) -> str:
    key = _get_aes_key()
    iv = os.urandom(16)
    padder = sym_padding.PKCS7(128).padder()
    padded = padder.update(plaintext.encode("utf-8")) + padder.finalize()
    encryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    cipher = encryptor.update(padded) + encryptor.finalize()
    return base64.b64encode(iv + cipher).decode("utf-8")


def _decrypt(token: str) -> str:
    key = _get_aes_key()
    raw = base64.b64decode(token)
    iv, cipher = raw[:16], raw[16:]
    decryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
    padded = decryptor.update(cipher) + decryptor.finalize()
    unpadder = sym_padding.PKCS7(128).unpadder()
    return (unpadder.update(padded) + unpadder.finalize()).decode("utf-8")


def save_chaoxing_credentials(user_id: str, username: str, password: str) -> None:
    payload = json.dumps({"username": username, "password": password}, ensure_ascii=False)
    encrypted = _encrypt(payload)
    (_creds_dir() / f"{user_id}.json").write_text(
        json.dumps({"v": 1, "data": encrypted}, ensure_ascii=False),
        encoding="utf-8",
    )


def save_chaoxing_session(user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    session_payload = {**(payload or {}), "updated_at": datetime.now(UTC).isoformat()}
    encrypted = _encrypt(json.dumps(session_payload, ensure_ascii=False))
    (_sessions_dir() / f"{user_id}.json").write_text(
        json.dumps({"v": 1, "data": encrypted}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return session_payload


def load_chaoxing_session(user_id: str) -> dict[str, Any] | None:
    path = _sessions_dir() / f"{user_id}.json"
    if not path.exists():
        return None
    try:
        wrapper = json.loads(path.read_text(encoding="utf-8"))
        return json.loads(_decrypt(wrapper["data"]))
    except Exception:
        return None


def has_chaoxing_session(user_id: str) -> bool:
    return (_sessions_dir() / f"{user_id}.json").exists()


def delete_chaoxing_session(user_id: str) -> None:
    path = _sessions_dir() / f"{user_id}.json"
    if path.exists():
        path.unlink()


def save_pending_chaoxing_qr_session(session_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    qr_payload = {**(payload or {}), "session_id": session_id, "updated_at": datetime.now(UTC).isoformat()}
    encrypted = _encrypt(json.dumps(qr_payload, ensure_ascii=False))
    (_qr_sessions_dir() / f"{session_id}.json").write_text(
        json.dumps({"v": 1, "data": encrypted}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return qr_payload


def load_pending_chaoxing_qr_session(session_id: str) -> dict[str, Any] | None:
    path = _qr_sessions_dir() / f"{session_id}.json"
    if not path.exists():
        return None
    try:
        wrapper = json.loads(path.read_text(encoding="utf-8"))
        return json.loads(_decrypt(wrapper["data"]))
    except Exception:
        return None


def delete_pending_chaoxing_qr_session(session_id: str) -> None:
    path = _qr_sessions_dir() / f"{session_id}.json"
    if path.exists():
        path.unlink()


def load_chaoxing_credentials(user_id: str) -> dict[str, str] | None:
    path = _creds_dir() / f"{user_id}.json"
    if not path.exists():
        return None
    try:
        wrapper = json.loads(path.read_text(encoding="utf-8"))
        return json.loads(_decrypt(wrapper["data"]))
    except Exception:
        return None


def delete_chaoxing_credentials(user_id: str) -> None:
    path = _creds_dir() / f"{user_id}.json"
    if path.exists():
        path.unlink()


def has_chaoxing_credentials(user_id: str) -> bool:
    return (_creds_dir() / f"{user_id}.json").exists()


def get_chaoxing_credential_username(user_id: str) -> str:
    creds = load_chaoxing_credentials(user_id)
    return str(creds.get("username", "")).strip() if creds else ""


def get_user_chaoxing_snapshot(user_id: str) -> dict[str, Any]:
    path = _snapshots_dir() / f"{user_id}.json"
    if not path.exists():
        return dict(_EMPTY_SNAPSHOT)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return dict(_EMPTY_SNAPSHOT)


def save_user_chaoxing_snapshot(user_id: str, data: dict[str, Any]) -> dict[str, Any]:
    snapshot = {**dict(_EMPTY_SNAPSHOT), **(data or {}), "updated_at": datetime.now(UTC).isoformat()}
    (_snapshots_dir() / f"{user_id}.json").write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return snapshot


def get_user_chaoxing_status(user_id: str) -> dict[str, Any]:
    path = _status_dir() / f"{user_id}.json"
    if not path.exists():
        return dict(_EMPTY_STATUS)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return {**dict(_EMPTY_STATUS), **payload}
    except Exception:
        return dict(_EMPTY_STATUS)


def save_user_chaoxing_status(user_id: str, data: dict[str, Any]) -> dict[str, Any]:
    current = get_user_chaoxing_status(user_id)
    payload = {**current, **(data or {})}
    (_status_dir() / f"{user_id}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return payload


def _normalize_course_entry(item: dict[str, Any], index: int) -> dict[str, Any]:
    course_id = str(item.get("course_id") or item.get("id") or f"chaoxing-course-{index}").strip()
    class_id = str(item.get("class_id") or item.get("clazz_id") or item.get("course_class_id") or "").strip()
    course_name = str(item.get("course_name") or item.get("name") or item.get("title") or f"超星课程 {index + 1}").strip()
    class_name = str(item.get("class_name") or item.get("clazz_name") or item.get("className") or "").strip()
    teacher_name = str(item.get("teacher_name") or item.get("teacher") or item.get("teacherName") or "").strip()
    student_count = int(item.get("student_count") or item.get("studentCount") or 0)
    return {
        "course_id": course_id,
        "class_id": class_id,
        "course_name": course_name,
        "class_name": class_name,
        "teacher_name": teacher_name,
        "student_count": student_count,
        "course_url": str(item.get("course_url") or item.get("url") or item.get("courseUrl") or "").strip(),
        "sync_source": str(item.get("sync_source") or item.get("source") or "chaoxing").strip(),
    }


def build_chaoxing_summary_from_snapshot(snapshot: dict[str, Any], status: dict[str, Any] | None = None) -> dict[str, Any]:
    source = snapshot or {}
    runtime = status or {}
    courses = [
        _normalize_course_entry(item, index)
        for index, item in enumerate(source.get("courses") or [])
        if isinstance(item, dict)
    ]
    class_count = len({item["class_id"] or item["class_name"] for item in courses if item["class_id"] or item["class_name"]})
    student_count = int(source.get("teacher_stats", {}).get("student_count") or 0)
    if not student_count:
        student_count = sum(item.get("student_count", 0) for item in courses)
    return {
        "account_name": source.get("account_name") or runtime.get("account_name") or "",
        "display_name": source.get("display_name") or runtime.get("display_name") or "",
        "school_name": source.get("school_name") or runtime.get("school_name") or "",
        "synced_username": source.get("synced_username") or runtime.get("bound_username") or "",
        "course_count": len(courses),
        "class_count": class_count,
        "student_count": student_count,
        "courses": courses,
        "homework": source.get("homework") or [],
        "homework_count": len(source.get("homework") or []),
        "updated_at": source.get("updated_at"),
        "connected": bool(runtime.get("connected", False)),
        "has_session": bool(runtime.get("has_session", False)),
        "auth_mode": runtime.get("auth_mode", "none"),
        "last_test_at": runtime.get("last_test_at"),
        "last_test_status": runtime.get("last_test_status", "not_tested"),
        "last_error": runtime.get("last_error", ""),
        "last_sync_at": runtime.get("last_sync_at"),
        "sync_status": runtime.get("sync_status", "idle"),
    }
