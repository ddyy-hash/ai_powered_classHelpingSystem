from __future__ import annotations

import base64
import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import padding as sym_padding


# ── 旧版全局快照文件（保留兼容性）──────────────────────────────────
MOOC_SNAPSHOT_FILE = Path(__file__).resolve().parent / "data" / "mooc_snapshot.json"

# ── 按用户划分的数据目录 ──────────────────────────────────────────
_DATA_DIR = Path(__file__).resolve().parent / "data"
_CREDS_DIR = _DATA_DIR / "mooc_creds"
_SNAPSHOTS_DIR = _DATA_DIR / "mooc_snapshots"
_SESSIONS_DIR = _DATA_DIR / "mooc_sessions"
_QR_SESSIONS_DIR = _DATA_DIR / "mooc_qr_sessions"

_EMPTY_SNAPSHOT: dict[str, Any] = {
    "courses": [],
    "learning_progress": [],
    "scores": [],
    "synced_login_id": "",
    "synced_open_uid": "",
    "teacher_stats": {},
    "updated_at": None,
}


# ── AES-256-CBC 凭据加解密 ───────────────────────────────────────

def _get_aes_key() -> bytes:
    """基于环境变量 `SECRET_KEY` 派生 32 字节 AES 密钥。"""
    secret = os.environ.get("SECRET_KEY", "default-insecure-key-change-me")
    return hashlib.sha256(secret.encode()).digest()  # 32 bytes


def _encrypt(plaintext: str) -> str:
    """加密字符串并返回可持久化的 Base64 文本。"""
    key = _get_aes_key()
    iv = os.urandom(16)
    padder = sym_padding.PKCS7(128).padder()
    padded = padder.update(plaintext.encode()) + padder.finalize()
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    ct = cipher.encryptor().update(padded) + cipher.encryptor().finalize()
    # 使用独立 encryptor 完成最终加密，避免复用对象。
    encryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    ct = encryptor.update(padded) + encryptor.finalize()
    return base64.b64encode(iv + ct).decode()


def _decrypt(token: str) -> str:
    """解密持久化后的 Base64 文本并返回原始字符串。"""
    key = _get_aes_key()
    raw = base64.b64decode(token)
    iv, ct = raw[:16], raw[16:]
    decryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
    padded = decryptor.update(ct) + decryptor.finalize()
    unpadder = sym_padding.PKCS7(128).unpadder()
    return (unpadder.update(padded) + unpadder.finalize()).decode()


# ── 按用户存储的凭据 ──────────────────────────────────────────────

def save_mooc_credentials(user_id: str, username: str, password: str) -> None:
    """加密存储用户的 MOOC 账号密码"""
    _CREDS_DIR.mkdir(parents=True, exist_ok=True)
    payload = json.dumps({"username": username, "password": password})
    encrypted = _encrypt(payload)
    (_CREDS_DIR / f"{user_id}.json").write_text(
        json.dumps({"v": 1, "data": encrypted}), encoding="utf-8"
    )


def load_mooc_credentials(user_id: str) -> dict[str, str] | None:
    """解密后返回用户名与密码，不存在时返回 `None`。"""
    path = _CREDS_DIR / f"{user_id}.json"
    if not path.exists():
        return None
    try:
        wrapper = json.loads(path.read_text(encoding="utf-8"))
        return json.loads(_decrypt(wrapper["data"]))
    except Exception:
        return None


def delete_mooc_credentials(user_id: str) -> None:
    path = _CREDS_DIR / f"{user_id}.json"
    if path.exists():
        path.unlink()


def has_mooc_credentials(user_id: str) -> bool:
    return (_CREDS_DIR / f"{user_id}.json").exists()


def get_mooc_credential_username(user_id: str) -> str:
    """仅返回用户名，供前端展示使用。"""
    creds = load_mooc_credentials(user_id)
    return creds.get("username", "") if creds else ""


def save_mooc_session(user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """加密保存用户的登录会话数据。"""
    _SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    session_payload = {**(payload or {}), "updated_at": datetime.now(UTC).isoformat()}
    encrypted = _encrypt(json.dumps(session_payload, ensure_ascii=False))
    (_SESSIONS_DIR / f"{user_id}.json").write_text(
        json.dumps({"v": 1, "data": encrypted}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return session_payload


def load_mooc_session(user_id: str) -> dict[str, Any] | None:
    """读取并解密用户的登录会话数据。"""
    path = _SESSIONS_DIR / f"{user_id}.json"
    if not path.exists():
        return None
    try:
        wrapper = json.loads(path.read_text(encoding="utf-8"))
        return json.loads(_decrypt(wrapper["data"]))
    except Exception:
        return None


def delete_mooc_session(user_id: str) -> None:
    path = _SESSIONS_DIR / f"{user_id}.json"
    if path.exists():
        path.unlink()


def has_mooc_session(user_id: str) -> bool:
    return (_SESSIONS_DIR / f"{user_id}.json").exists()


def save_pending_mooc_qr_session(session_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """保存等待扫码确认的临时会话。"""
    _QR_SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    qr_payload = {**(payload or {}), "session_id": session_id, "updated_at": datetime.now(UTC).isoformat()}
    encrypted = _encrypt(json.dumps(qr_payload, ensure_ascii=False))
    (_QR_SESSIONS_DIR / f"{session_id}.json").write_text(
        json.dumps({"v": 1, "data": encrypted}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return qr_payload


def load_pending_mooc_qr_session(session_id: str) -> dict[str, Any] | None:
    """读取等待扫码确认的临时会话。"""
    path = _QR_SESSIONS_DIR / f"{session_id}.json"
    if not path.exists():
        return None
    try:
        wrapper = json.loads(path.read_text(encoding="utf-8"))
        return json.loads(_decrypt(wrapper["data"]))
    except Exception:
        return None


def delete_pending_mooc_qr_session(session_id: str) -> None:
    path = _QR_SESSIONS_DIR / f"{session_id}.json"
    if path.exists():
        path.unlink()


# ── 按用户存储的学习快照 ────────────────────────────────────────────

def get_user_mooc_snapshot(user_id: str) -> dict[str, Any]:
    """读取指定用户的学习快照，不存在时返回空快照模板。"""
    _SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    path = _SNAPSHOTS_DIR / f"{user_id}.json"
    if not path.exists():
        return dict(_EMPTY_SNAPSHOT)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return dict(_EMPTY_SNAPSHOT)


def save_user_mooc_snapshot(user_id: str, data: dict[str, Any]) -> dict[str, Any]:
    """保存指定用户的学习快照，并刷新更新时间。"""
    _SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    snapshot = {**data, "updated_at": datetime.now(UTC).isoformat()}
    (_SNAPSHOTS_DIR / f"{user_id}.json").write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return snapshot


# ── 旧版全局快照接口（无用户上下文时兜底兼容）────────────────────

def _load_snapshot() -> dict[str, Any]:
    """读取旧版全局快照，不存在时返回空快照模板。"""
    MOOC_SNAPSHOT_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not MOOC_SNAPSHOT_FILE.exists():
        return dict(_EMPTY_SNAPSHOT)
    try:
        return json.loads(MOOC_SNAPSHOT_FILE.read_text(encoding="utf-8"))
    except Exception:
        return dict(_EMPTY_SNAPSHOT)


def save_mooc_snapshot(
    *,
    courses: list[dict[str, Any]],
    teacher_stats: dict[str, Any] | None = None,
    learning_progress: list[dict[str, Any]] | None = None,
    scores: list[dict[str, Any]] | None = None,
    synced_login_id: str | None = None,
    synced_open_uid: str | None = None,
) -> dict[str, Any]:
    """保存旧版全局快照，兼容未传用户上下文的调用方。"""
    snapshot = {
        "courses": courses,
        "learning_progress": learning_progress or [],
        "scores": scores or [],
        "synced_login_id": synced_login_id or "",
        "synced_open_uid": synced_open_uid or "",
        "teacher_stats": teacher_stats or {},
        "updated_at": datetime.now(UTC).isoformat(),
    }
    MOOC_SNAPSHOT_FILE.parent.mkdir(parents=True, exist_ok=True)
    MOOC_SNAPSHOT_FILE.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return snapshot


def get_mooc_snapshot() -> dict[str, Any]:
    """获取旧版全局快照。"""
    return _load_snapshot()
