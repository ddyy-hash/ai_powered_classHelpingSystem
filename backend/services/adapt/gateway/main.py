"""ADAPT - Third-party platform gateway service."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timezone
from typing import Any
from urllib.parse import urlparse

import httpx as _httpx

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response as _FastAPIResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from common.database.postgresql import AsyncSessionLocal
from common.security import create_access_token, create_refresh_token, decode_token
from common.models.response import ResponseModel
from common.models.response import UserResponse

# ── 每用户并发锁（#17：防止同一用户并发 sync/scrape 导致文件竞争）───────────
_USER_SYNC_LOCKS: dict[str, asyncio.Lock] = {}

def _get_user_lock(user_id: str) -> asyncio.Lock:
    if user_id not in _USER_SYNC_LOCKS:
        _USER_SYNC_LOCKS[user_id] = asyncio.Lock()
    return _USER_SYNC_LOCKS[user_id]
from services.adapt.gateway.dingtalk_app import (
    build_dingtalk_auth_url,
    exchange_auth_code_for_user_identity,
    get_jsapi_config,
    sync_dingtalk_departments_and_users,
)
from services.adapt.gateway.mooc import (
    build_mooc_launch_url,
    build_mooc_login_url,
    build_mooc_summary_from_snapshot,
    fetch_mooc_course_catalog,
    fetch_mooc_learning_snapshot,
)
from services.adapt.gateway.chaoxing_scraper import (
    create_chaoxing_qr_login_session,
    poll_chaoxing_qr_login_session,
    scrape_chaoxing_snapshot,
    scrape_chaoxing_snapshot_with_session,
    scrape_chaoxing_homework_with_session,
    _resolve_image_content_type,
)
from services.adapt.gateway.chaoxing_store import (
    build_chaoxing_summary_from_snapshot,
    delete_pending_chaoxing_qr_session,
    delete_chaoxing_session,
    get_chaoxing_credential_username,
    has_chaoxing_session,
    get_user_chaoxing_snapshot,
    get_user_chaoxing_status,
    has_chaoxing_credentials,
    load_pending_chaoxing_qr_session,
    load_chaoxing_credentials,
    load_chaoxing_session,
    save_chaoxing_session,
    save_chaoxing_credentials,
    save_pending_chaoxing_qr_session,
    save_user_chaoxing_snapshot,
    save_user_chaoxing_status,
)
from services.adapt.gateway.mooc_scraper import (
    create_mooc_qr_login_session,
    login_mooc_browser_session,
    poll_mooc_qr_login_session,
    scrape_mooc_snapshot,
    scrape_mooc_snapshot_with_session,
)
from services.adapt.gateway.mooc_store import (
    get_mooc_snapshot, save_mooc_snapshot,
    save_mooc_credentials, load_mooc_credentials, has_mooc_credentials,
    get_mooc_credential_username, get_user_mooc_snapshot, save_user_mooc_snapshot,
    delete_mooc_session, has_mooc_session, load_mooc_session, save_mooc_session,
    delete_pending_mooc_qr_session, load_pending_mooc_qr_session, save_pending_mooc_qr_session,
)
from services.adapt.gateway.application_showcase import build_application_showcase_payload
from services.intelligence.evaluate.main import apply_mastery_signals as _apply_mastery_signals
from services.adapt.gateway.dingtalk_app_crypto import (
    decrypt_callback_payload,
    encrypt_callback_payload,
    verify_callback_signature,
)
from services.adapt.gateway.dingtalk_app_store import (
    append_callback_event_log,
    bind_dingtalk_identity,
    get_bound_identity_for_user,
    get_org_snapshot,
    get_platform_user_by_union_id,
    list_callback_event_logs,
    list_identity_bindings,
    save_org_snapshot,
)
from services.adapt.gateway.notifier import (
    deliver_dingtalk_event,
    get_dingtalk_delivery_logs,
)
from services.adapt.gateway.state import (
    configure_platform_state,
    get_platform_snapshot,
    mark_platform_sync,
    platform_configs,
)
from services.adapt.gateway.user_bindings import (
    delete_user_dingtalk_binding,
    get_user_dingtalk_binding_snapshot,
    resolve_dingtalk_runtime_config,
    upsert_user_dingtalk_binding,
)
from services.data.homework.main import Homework
from services.intelligence.warning.main import Warning
from services.knowledge.rag.main import RAGDocument
from services.base.auth.main import User, get_current_user, get_user_from_db
from common.core.config import settings

router = APIRouter(prefix="/adapt/gateway", tags=["Platform Adapt"])


class PlatformConfig(BaseModel):
    platform: str
    mode: str | None = None
    api_key: str | None = None
    api_secret: str | None = None
    base_url: str | None = None
    school_id: str | None = None
    school_name: str | None = None
    school_role: str | None = None
    notify_url: str | None = None
    error_url: str | None = None
    return_url: str | None = None
    webhook_url: str | None = None
    sign_secret: str | None = None
    keyword: str | None = None
    notification_events: list[str] = Field(default_factory=list)
    message_templates: dict[str, dict[str, str]] = Field(default_factory=dict)
    retry_policy: dict[str, Any] = Field(default_factory=dict)
    app_key: str | None = None
    app_secret: str | None = None
    corp_id: str | None = None
    agent_id: str | None = None
    callback_url: str | None = None
    event_token: str | None = None
    aes_key: str | None = None
    username: str | None = None
    password: str | None = None
    enabled: bool = True


class DingTalkBindingConfig(BaseModel):
    mode: str | None = None
    webhook_url: str | None = None
    sign_secret: str | None = None
    keyword: str | None = None
    notification_events: list[str] = Field(default_factory=list)
    message_templates: dict[str, dict[str, str]] = Field(default_factory=dict)
    retry_policy: dict[str, Any] = Field(default_factory=dict)
    app_key: str | None = None
    app_secret: str | None = None
    corp_id: str | None = None
    agent_id: str | None = None
    callback_url: str | None = None
    event_token: str | None = None
    aes_key: str | None = None
    username: str | None = None
    password: str | None = None
    enabled: bool = True


class DingTalkAuthExchangeRequest(BaseModel):
    code: str
    state: str | None = None


class DingTalkIdentityBindRequest(BaseModel):
    union_id: str
    open_id: str = ""
    profile: dict[str, Any] = Field(default_factory=dict)


class MoocSyncRequest(BaseModel):
    login_id: str | None = None
    open_uid: str | None = None
    username: str | None = None
    password: str | None = None


class MoocQrStartRequest(BaseModel):
    return_url: str | None = None


class ChaoxingQrStartRequest(BaseModel):
    pcrefer: str | None = None


def _resolve_chaoxing_qr_pcrefer(candidate: str | None) -> str:
    fallback = "https://v8.chaoxing.com/"
    value = str(candidate or "").strip()
    if not value:
        return fallback
    try:
        parsed = urlparse(value)
    except Exception:
        return fallback
    host = (parsed.hostname or "").lower()
    if host.endswith("chaoxing.com"):
        return value
    return fallback


def _platform_catalog() -> list[dict[str, str]]:
    return [
        {"id": "chaoxing", "name": "超星学习通", "status": "supported"},
        {"id": "dingtalk", "name": "钉钉", "status": "supported"},
        {"id": "mooc", "name": "中国大学 MOOC", "status": "supported"},
        {"id": "other", "name": "其他平台", "status": "beta"},
    ]


async def _build_sync_context() -> dict[str, Any]:
    async with AsyncSessionLocal() as session:
        homework_total = (await session.execute(select(func.count(Homework.id)))).scalar() or 0
        warning_total = (
            await session.execute(select(func.count(Warning.id)).where(Warning.status == "active"))
        ).scalar() or 0
        rag_total = (await session.execute(select(func.count(RAGDocument.id)))).scalar() or 0

    return {
        "homework_total": homework_total,
        "warning_total": warning_total,
        "rag_total": rag_total,
        "synced_at": datetime.now(UTC).isoformat(),
    }


def _ensure_platform_configured(platform: str) -> dict[str, Any]:
    config = platform_configs.get(platform)
    if not config:
        raise HTTPException(status_code=404, detail="Platform not configured")
    return config


def _ensure_mooc_config() -> dict[str, Any]:
    config = _ensure_platform_configured("mooc")
    if not config.get("enabled", True):
        raise HTTPException(status_code=400, detail="MOOC integration is disabled")
    if not config.get("api_key"):
        raise HTTPException(status_code=400, detail="MOOC appId is required")
    return config


def _ensure_dingtalk_robot_config() -> dict[str, Any]:
    config = _ensure_platform_configured("dingtalk")
    if (config.get("mode") or "robot") != "robot":
        raise HTTPException(status_code=400, detail="DingTalk robot mode is not configured")
    if not config.get("webhook_url"):
        raise HTTPException(status_code=400, detail="Webhook URL is required")
    if not config.get("enabled", True):
        raise HTTPException(status_code=400, detail="DingTalk integration is disabled")
    return config


def _ensure_dingtalk_app_config() -> dict[str, Any]:
    config = _ensure_platform_configured("dingtalk")
    if config.get("mode") != "app":
        raise HTTPException(status_code=400, detail="DingTalk app mode is not configured")
    if not config.get("app_key"):
        raise HTTPException(status_code=400, detail="AppKey is required")
    if not config.get("corp_id"):
        raise HTTPException(status_code=400, detail="CorpId is required")
    if not config.get("agent_id"):
        raise HTTPException(status_code=400, detail="AgentId is required")
    if not config.get("enabled", True):
        raise HTTPException(status_code=400, detail="DingTalk integration is disabled")
    return config


def _ensure_admin(current_user: UserResponse) -> None:
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )


def _ensure_binding_user_exists(user_id: str) -> None:
    if not str(user_id or "").strip():
        raise HTTPException(status_code=400, detail="User ID is required")


async def _get_user_by_id(user_id: str) -> User | None:
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()


async def _build_platform_tokens_for_user(user_id: str) -> dict[str, Any]:
    user = await _get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Bound platform user not found")

    return {
        "access_token": create_access_token(data={"sub": user.username}),
        "refresh_token": create_refresh_token(data={"sub": user.username}),
        "token_type": "Bearer",
    }


def _resolve_public_app_base_url(request: Request | None = None) -> str:
    if settings.APP_BASE_URL:
        return settings.APP_BASE_URL.rstrip("/")
    if settings.PUBLIC_WEB_DOMAIN:
        scheme = (settings.PUBLIC_WEB_SCHEME or "https").strip() or "https"
        return f"{scheme}://{settings.PUBLIC_WEB_DOMAIN}".rstrip("/")
    if request is not None:
        return str(request.base_url).rstrip("/")
    return "http://localhost:5173"


def _callback_owner_key(config: dict[str, Any]) -> str:
    return config.get("corp_id") or config.get("app_key") or ""


def _ensure_enabled_robot_binding(config: dict[str, Any] | None) -> dict[str, Any]:
    if not config:
        raise HTTPException(status_code=404, detail="DingTalk binding not configured")
    if (config.get("mode") or "robot") != "robot":
        raise HTTPException(status_code=400, detail="DingTalk robot mode is not configured")
    if not config.get("enabled", True):
        raise HTTPException(status_code=400, detail="DingTalk binding is disabled")
    if not config.get("webhook_url"):
        raise HTTPException(status_code=400, detail="Webhook URL is required")
    return config


def _ensure_enabled_app_binding(config: dict[str, Any] | None) -> dict[str, Any]:
    if not config:
        raise HTTPException(status_code=404, detail="DingTalk binding not configured")
    if config.get("mode") != "app":
        raise HTTPException(status_code=400, detail="DingTalk app mode is not configured")
    if not config.get("enabled", True):
        raise HTTPException(status_code=400, detail="DingTalk binding is disabled")
    if not config.get("app_key"):
        raise HTTPException(status_code=400, detail="AppKey is required")
    if not config.get("corp_id"):
        raise HTTPException(status_code=400, detail="CorpId is required")
    if not config.get("agent_id"):
        raise HTTPException(status_code=400, detail="AgentId is required")
    return config


@router.get("/platforms", response_model=ResponseModel)
async def list_platforms():
    snapshots = {
        platform["id"]: get_platform_snapshot(platform["id"])
        for platform in _platform_catalog()
    }
    return ResponseModel(
        code=200,
        message="success",
        data={
            "platforms": [
                {**platform, **snapshots[platform["id"]]}
                for platform in _platform_catalog()
            ]
        },
    )


@router.post("/config/{platform}", response_model=ResponseModel)
async def configure_platform(
    platform: str,
    config: PlatformConfig,
    current_user: UserResponse = Depends(get_current_user),
):
    if platform == "chaoxing":
        data = config.model_dump()
        username = (data.get("username") or "").strip()
        password = (data.get("password") or "").strip()
        if username and password:
            save_chaoxing_credentials(str(current_user.id), username, password)
            save_user_chaoxing_status(
                str(current_user.id),
                {
                    "bound_username": username,
                    "connected": False,
                    "has_session": False,
                    "auth_mode": "password",
                    "last_test_status": "not_tested",
                    "last_error": "",
                    "sync_status": "idle",
                    "last_sync_at": None,
                },
            )
        safe = {
            k: v
            for k, v in data.items()
            if k not in ("username", "password", "api_key", "api_secret", "aes_key")
        }
        safe["mode"] = "scrape"
        safe["connected"] = False
        configure_platform_state(platform, safe)
        status_snapshot = get_user_chaoxing_status(str(current_user.id))
        return ResponseModel(
            code=200,
            message="Chaoxing configuration saved",
            data={
                "connected": bool(status_snapshot.get("connected", False)),
                "has_credentials": has_chaoxing_credentials(str(current_user.id)),
                "username": get_chaoxing_credential_username(str(current_user.id)),
            },
        )
    if platform == "mooc":
        data = config.model_dump()
        username = (data.get("username") or "").strip()
        password = (data.get("password") or "").strip()
        if username and password:
            save_mooc_credentials(str(current_user.id), username, password)
        elif username:
            existing = load_mooc_credentials(str(current_user.id))
            if existing:
                save_mooc_credentials(str(current_user.id), username, existing["password"])
        safe = {k: v for k, v in data.items() if k not in ("username", "password", "api_key", "api_secret", "aes_key")}
        safe["mode"] = "scrape"
        safe["connected"] = has_mooc_credentials(str(current_user.id))
        configure_platform_state(platform, safe)
        return ResponseModel(code=200, message="MOOC配置保存成功", data={"connected": safe["connected"]})
    result = configure_platform_state(platform, config.model_dump())
    return ResponseModel(code=200, message="配置保存成功", data=result)


@router.get("/config/{platform}", response_model=ResponseModel)
async def get_platform_config(
    platform: str,
    current_user: UserResponse = Depends(get_current_user),
):
    if platform == "chaoxing":
        snap = get_platform_snapshot(platform) if platform in platform_configs else {}
        status_snapshot = get_user_chaoxing_status(str(current_user.id))
        session_payload = load_chaoxing_session(str(current_user.id)) or {}
        return ResponseModel(
            code=200,
            message="success",
            data={
                **snap,
                "mode": "scrape",
                "username": get_chaoxing_credential_username(str(current_user.id)),
                "password": "",
                "has_credentials": has_chaoxing_credentials(str(current_user.id)),
                "has_session": has_chaoxing_session(str(current_user.id)),
                "auth_mode": status_snapshot.get("auth_mode", "none"),
                "connected": bool(status_snapshot.get("connected", False)),
                "last_test_at": status_snapshot.get("last_test_at"),
                "last_test_status": status_snapshot.get("last_test_status", "not_tested"),
                "last_error": status_snapshot.get("last_error", ""),
                "sync_status": status_snapshot.get("sync_status", "idle"),
                "last_sync_at": status_snapshot.get("last_sync_at"),
                "session_bound_at": session_payload.get("updated_at"),
            },
        )
    if platform == "mooc":
        snap = get_platform_snapshot(platform) if platform in platform_configs else {}
        snap["username"] = get_mooc_credential_username(str(current_user.id))
        snap["has_credentials"] = has_mooc_credentials(str(current_user.id))
        session_payload = load_mooc_session(str(current_user.id)) or {}
        snap["has_session"] = has_mooc_session(str(current_user.id))
        snap["auth_mode"] = "browser" if snap["has_session"] else "password"
        snap["session_bound_at"] = session_payload.get("updated_at")
        snap["connected"] = bool(snap["has_credentials"] or snap["has_session"])
        snap["password"] = ""
        return ResponseModel(code=200, message="success", data=snap)
    if platform not in platform_configs:
        raise HTTPException(status_code=404, detail="Platform not configured")
    return ResponseModel(code=200, message="success", data=get_platform_snapshot(platform))


@router.post("/sync/{platform}", response_model=ResponseModel)
async def sync_platform_data(platform: str):
    if platform == "dingtalk":
        config = _ensure_dingtalk_robot_config()
        result = await deliver_dingtalk_event(
            "sync_summary",
            await _build_sync_context(),
            config=config,
        )
        if not result["success"]:
            raise HTTPException(status_code=502, detail=result.get("errmsg") or result.get("error"))

    snapshot = mark_platform_sync(platform)
    return ResponseModel(code=200, message="同步任务已触发", data=snapshot)


@router.post("/test/{platform}", response_model=ResponseModel)
async def test_platform_connection(platform: str):
    if platform != "dingtalk":
        raise HTTPException(status_code=400, detail="Only DingTalk test is currently supported")

    config = _ensure_dingtalk_robot_config()
    result = await deliver_dingtalk_event(
        "test_message",
        {"app_name": "AI Agent Education Platform"},
        config=config,
    )

    if not result["success"]:
        raise HTTPException(status_code=502, detail=result.get("errmsg") or result.get("error"))

    snapshot = configure_platform_state(
        platform,
        {
            **config,
            "last_test_at": datetime.now(UTC).isoformat(),
            "last_test_status": "success",
        },
    )

    return ResponseModel(code=200, message="钉钉连接测试成功", data={**snapshot, "result": result})


@router.get("/logs/{platform}", response_model=ResponseModel)
async def get_platform_logs(platform: str, limit: int = Query(default=50, ge=1, le=200)):
    if platform != "dingtalk":
        raise HTTPException(status_code=400, detail="Only DingTalk logs are available right now")

    logs = get_dingtalk_delivery_logs(limit=limit)
    return ResponseModel(code=200, message="success", data={"logs": logs, "total": len(logs)})


@router.get("/status/{platform}", response_model=ResponseModel)
async def get_platform_status(platform: str):
    return ResponseModel(code=200, message="success", data=get_platform_snapshot(platform))


@router.get("/mooc/launch-url", response_model=ResponseModel)
async def get_mooc_launch_url(
    course_id: str = Query(..., min_length=1),
    target: str = Query(default="course-home"),
):
    config = _ensure_mooc_config()
    launch_url = build_mooc_launch_url(
        base_url=config.get("base_url") or "https://www.icourse163.org",
        course_id=course_id,
        target=target,
        school_id=config.get("school_id"),
    )
    return ResponseModel(code=200, message="success", data={"launch_url": launch_url})


@router.get("/mooc/login-url", response_model=ResponseModel)
async def get_mooc_login_url(
    request: Request,
    login_id: str = Query(..., min_length=1),
    nick_name: str = Query(..., min_length=1),
    real_name: str = Query(..., min_length=1),
    notify_url: str | None = Query(default=None),
    error_url: str | None = Query(default=None),
    return_url: str | None = Query(default=None),
    school_name: str | None = Query(default=None),
    school_role: str | None = Query(default="teacher"),
    email: str | None = Query(default=None),
    phone_number: str | None = Query(default=None),
    teacher_no: str | None = Query(default=None),
    student_no: str | None = Query(default=None),
    auto_verify: bool = Query(default=False),
):
    config = _ensure_mooc_config()
    if not config.get("aes_key"):
        raise HTTPException(status_code=400, detail="MOOC aesKey is required")
    public_app_base_url = _resolve_public_app_base_url(request)
    resolved_notify_url = notify_url or config.get("notify_url") or f"{public_app_base_url}/dashboard"
    resolved_error_url = error_url or config.get("error_url") or f"{public_app_base_url}/integrations"
    resolved_return_url = return_url or config.get("return_url") or f"{public_app_base_url}/dashboard"

    login_url = build_mooc_login_url(
        base_url=config.get("base_url") or "https://www.icourse163.org",
        app_id=config.get("api_key", ""),
        aes_key=config.get("aes_key", ""),
        login_id=login_id,
        nick_name=nick_name,
        real_name=real_name,
        notify_url=resolved_notify_url,
        error_url=resolved_error_url,
        return_url=resolved_return_url,
        school_name=school_name or config.get("school_name"),
        school_role=school_role or config.get("school_role") or "teacher",
        email=email,
        phone_number=phone_number,
        teacher_no=teacher_no,
        student_no=student_no,
        auto_verify=auto_verify,
    )
    return ResponseModel(code=200, message="success", data={"login_url": login_url})


async def _resolve_mooc_snapshot_for_user(
    user_id: str,
    *,
    username: str = "",
    password: str = "",
) -> dict[str, Any]:
    session_payload = load_mooc_session(user_id)
    if session_payload:
        try:
            return await scrape_mooc_snapshot_with_session(session_payload)
        except ValueError:
            delete_mooc_session(user_id)

    creds = load_mooc_credentials(user_id)
    if username and password:
        creds = {"username": username, "password": password}
        save_mooc_credentials(user_id, username, password)
    elif username and creds and str(creds.get("username") or "").strip() == username:
        creds = {"username": username, "password": creds["password"]}

    if not creds:
        raise HTTPException(status_code=400, detail="请先在平台接入页面配置您的中国大学MOOC账号密码")

    browser_errors: list[str] = []
    try:
        new_session = await login_mooc_browser_session(creds["username"], creds["password"])
        save_mooc_session(user_id, new_session)
        return await scrape_mooc_snapshot_with_session(new_session)
    except ValueError as exc:
        browser_errors.append(str(exc))
    except Exception as exc:
        browser_errors.append(f"MOOC 浏览器登录失败: {exc}")

    try:
        return await scrape_mooc_snapshot(creds["username"], creds["password"])
    except ValueError as exc:
        detail = "；".join([*browser_errors, str(exc)]).strip("；")
        raise HTTPException(status_code=401, detail=detail or str(exc))
    except Exception as exc:
        detail = "；".join([*browser_errors, f"抓取MOOC数据失败: {exc}"]).strip("；")
        raise HTTPException(status_code=502, detail=detail or f"抓取MOOC数据失败: {exc}")


@router.post("/mooc/qr/start", response_model=ResponseModel)
async def start_mooc_qr_binding(
    _payload: MoocQrStartRequest | None = Body(default=None),
    current_user: UserResponse = Depends(get_current_user),
):
    session_payload = await create_mooc_qr_login_session()
    save_pending_mooc_qr_session(
        session_payload["session_id"],
        {**session_payload, "user_id": str(current_user.id)},
    )
    return ResponseModel(
        code=200,
        message="success",
        data={
            "session_id": session_payload["session_id"],
            "qr_url": session_payload["qr_url"],
            "qr_data_url": session_payload.get("qr_data_url", ""),
            "expires_at": session_payload.get("expires_at"),
            "state": "pending",
        },
    )


@router.get("/mooc/qr/status/{session_id}", response_model=ResponseModel)
async def get_mooc_qr_binding_status(
    session_id: str,
    current_user: UserResponse = Depends(get_current_user),
):
    qr_session = load_pending_mooc_qr_session(session_id)
    if not qr_session:
        raise HTTPException(status_code=404, detail="MOOC 二维码会话不存在或已过期")
    if str(qr_session.get("user_id")) != str(current_user.id):
        raise HTTPException(status_code=403, detail="MOOC 二维码会话不属于当前用户")

    # #1：服务端强制 TTL，expires_at 超时直接返回 expired
    expires_at_str = qr_session.get("expires_at") or ""
    if expires_at_str:
        try:
            exp = datetime.fromisoformat(expires_at_str.replace("Z", "+00:00"))
            if datetime.now(timezone.utc) > exp:
                delete_pending_mooc_qr_session(session_id)
                return ResponseModel(code=200, message="success", data={
                    "session_id": session_id, "state": "expired",
                    "message": "MOOC 二维码已超时，请重新获取",
                })
        except Exception:
            pass

    result = await poll_mooc_qr_login_session(qr_session)
    if result["state"] == "pending":
        return ResponseModel(
            code=200, message="success",
            data={"session_id": session_id, "state": "pending",
                  "code_status": result.get("code_status", 0)},
        )

    if result["state"] == "expired":
        delete_pending_mooc_qr_session(session_id)
        return ResponseModel(
            code=200, message="success",
            data={"session_id": session_id, "state": "expired",
                  "message": result.get("message", "MOOC 二维码已失效")},
        )

    # confirmed — #17：加用户锁，#7：try/finally 保证清理
    bound_session = {"cookies": result.get("cookies", []), "auth_mode": "qr"}
    user_id = str(current_user.id)
    async with _get_user_lock(user_id):
        try:
            snapshot = await scrape_mooc_snapshot_with_session(bound_session)
            save_mooc_session(user_id, bound_session)
            persisted_snapshot = save_user_mooc_snapshot(user_id, snapshot)
        except Exception as exc:
            raise HTTPException(
                status_code=502,
                detail=f"MOOC 扫码成功，但课程数据抓取失败（{exc}）。请在'同步课程'中重试。"
            )
        finally:
            delete_pending_mooc_qr_session(session_id)  # 无论成功失败都清理

    summary = build_mooc_summary_from_snapshot(persisted_snapshot)
    return ResponseModel(
        code=200, message="success",
        data={"session_id": session_id, "state": "confirmed",
              "session_bound_at": datetime.now(timezone.utc).isoformat(), **summary},
    )


@router.post("/mooc/sync", response_model=ResponseModel)
async def sync_mooc_catalog(
    payload: MoocSyncRequest | None = Body(default=None),
    current_user: UserResponse = Depends(get_current_user),
):
    requested_username = str(payload.username or "").strip() if payload else ""
    requested_password = str(payload.password or "").strip() if payload else ""

    raw_snapshot = await _resolve_mooc_snapshot_for_user(
        str(current_user.id),
        username=requested_username,
        password=requested_password,
    )
    snapshot = save_user_mooc_snapshot(str(current_user.id), raw_snapshot)
    mark_platform_sync("mooc")

    # ── ETL bridge: MOOC scores → mastery_records ──────────────────────────
    mastery_signals_applied = 0
    try:
        scores = snapshot.get("scores") or []
        learning_progress = snapshot.get("learning_progress") or []
        progress_map = {lp["term_id"]: lp for lp in learning_progress if lp.get("term_id")}
        signals: list[dict] = []
        for score_item in scores:
            term_id = score_item.get("term_id") or score_item.get("termId")
            if not term_id:
                continue
            term_score = float(score_item.get("term_score") or score_item.get("termScore") or 0)
            course_name = score_item.get("course_name") or score_item.get("courseName") or f"课程_{term_id}"
            lp = progress_map.get(term_id, {})
            progress_pct = float(lp.get("progress") or lp.get("courseProgress") or 50)
            signals.append({
                "knowledge_point": course_name,
                "target_score_ratio": min(0.96, max(0.04, term_score / 100.0)),
                "confidence": min(0.90, max(0.10, progress_pct / 100.0)),
                "difficulty": 0.5,
                "meta_data": {
                    "term_id": term_id,
                    "term_score": term_score,
                    "progress_pct": progress_pct,
                },
            })
        if signals:
            await _apply_mastery_signals(
                student_id=str(current_user.id),
                signals=signals,
                source_type="mooc_sync",
                source_id=snapshot.get("synced_open_uid") or "mooc",
            )
            mastery_signals_applied = len(signals)
    except Exception as _etl_err:
        pass  # ETL failure must not break the sync response

    return ResponseModel(
        code=200,
        message="同步成功",
        data={
            "course_count": len(snapshot.get("courses", [])),
            "updated_at": snapshot.get("updated_at"),
            "synced_login_id": snapshot.get("synced_login_id", ""),
            "auth_mode": snapshot.get("auth_mode", "unknown"),
            "mastery_signals_applied": mastery_signals_applied,
        },
    )


@router.get("/mooc/summary", response_model=ResponseModel)
async def get_mooc_summary(current_user: UserResponse = Depends(get_current_user)):
    snapshot = get_user_mooc_snapshot(str(current_user.id))
    return ResponseModel(code=200, message="success", data=build_mooc_summary_from_snapshot(snapshot))


async def _resolve_chaoxing_snapshot_for_user(user_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
    session_payload = load_chaoxing_session(user_id)
    if session_payload:
        try:
            snapshot = await scrape_chaoxing_snapshot_with_session(session_payload)
            status_snapshot = save_user_chaoxing_status(
                user_id,
                {
                    "connected": True,
                    "has_session": True,
                    "auth_mode": "qr",
                    "last_test_at": datetime.now(UTC).isoformat(),
                    "last_test_status": "success",
                    "last_error": "",
                    "account_name": snapshot.get("account_name", ""),
                    "display_name": snapshot.get("display_name", ""),
                    "school_name": snapshot.get("school_name", ""),
                },
            )
            return snapshot, status_snapshot
        except ValueError as exc:
            save_user_chaoxing_status(
                user_id,
                {
                    "connected": False,
                    "has_session": False,
                    "auth_mode": "qr",
                    "last_test_at": datetime.now(UTC).isoformat(),
                    "last_test_status": "failed",
                    "last_error": str(exc),
                },
            )
            delete_chaoxing_session(user_id)
            raise HTTPException(status_code=401, detail="超星会话已失效，请重新扫码")
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"超星会话校验失败: {exc}")

    creds = load_chaoxing_credentials(user_id)
    if not creds:
        raise HTTPException(status_code=400, detail="请先扫码绑定超星登录态")
    try:
        snapshot = await scrape_chaoxing_snapshot(creds["username"], creds["password"])
    except ValueError as exc:
        save_user_chaoxing_status(
            user_id,
            {
                "bound_username": creds["username"],
                "connected": False,
                "last_test_at": datetime.now(UTC).isoformat(),
                "last_test_status": "failed",
                "last_error": str(exc),
                "auth_mode": "password",
            },
        )
        raise HTTPException(status_code=401, detail=str(exc))
    except Exception as exc:
        save_user_chaoxing_status(
            user_id,
            {
                "bound_username": creds["username"],
                "connected": False,
                "last_test_at": datetime.now(UTC).isoformat(),
                "last_test_status": "failed",
                "last_error": f"超星连接测试失败: {exc}",
                "auth_mode": "password",
            },
        )
        raise HTTPException(status_code=502, detail=f"超星连接测试失败: {exc}")

    status_snapshot = save_user_chaoxing_status(
        user_id,
        {
            "bound_username": creds["username"],
            "connected": True,
            "has_session": False,
            "auth_mode": "password",
            "last_test_at": datetime.now(UTC).isoformat(),
            "last_test_status": "success",
            "last_error": "",
            "account_name": snapshot.get("account_name", ""),
            "display_name": snapshot.get("display_name", ""),
            "school_name": snapshot.get("school_name", ""),
        },
    )
    return snapshot, status_snapshot


@router.post("/chaoxing/qr/start", response_model=ResponseModel)
async def start_chaoxing_qr_binding(
    payload: ChaoxingQrStartRequest | None = Body(default=None),
    current_user: UserResponse = Depends(get_current_user),
):
    session_payload = await create_chaoxing_qr_login_session(
        pcrefer=_resolve_chaoxing_qr_pcrefer(payload.pcrefer if payload else None),
    )
    save_pending_chaoxing_qr_session(
        session_payload["session_id"],
        {**session_payload, "user_id": str(current_user.id)},
    )
    # 同时返回外部二维码地址与后端代理地址，降低浏览器侧跨域和 Referer 限制带来的影响。
    session_id = session_payload["session_id"]
    return ResponseModel(
        code=200,
        message="success",
        data={
            "session_id": session_id,
            "qr_url": f"/api/v1/adapt/gateway/chaoxing/qr/image/{session_id}",
            "qr_data_url": session_payload.get("qr_data_url", ""),
            "qr_url_external": session_payload["qr_url"],
            "expires_at": session_payload.get("expires_at"),
            "state": "pending",
        },
    )


@router.get("/chaoxing/qr/image/{session_id}")
async def proxy_chaoxing_qr_image(
    session_id: str,
):
    """Proxy the Chaoxing QR image through backend to avoid browser CORS/Referer blocks."""
    qr_session = load_pending_chaoxing_qr_session(session_id)
    if not qr_session:
        raise HTTPException(status_code=404, detail="QR session not found or expired")
    qr_url = qr_session.get("qr_url", "")
    if not qr_url:
        raise HTTPException(status_code=404, detail="QR URL not available")
    try:
        async with _httpx.AsyncClient(timeout=_httpx.Timeout(15.0), follow_redirects=True) as client:
            resp = await client.get(qr_url, headers={"Referer": "https://passport2.chaoxing.com/"})
            content_type = _resolve_image_content_type(
                resp.content,
                resp.headers.get("content-type", "image/png"),
            )
            return _FastAPIResponse(content=resp.content, media_type=content_type)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to fetch QR image: {exc}") from exc


@router.get("/chaoxing/qr/status/{session_id}", response_model=ResponseModel)
async def get_chaoxing_qr_binding_status(
    session_id: str,
    current_user: UserResponse = Depends(get_current_user),
):
    qr_session = load_pending_chaoxing_qr_session(session_id)
    if not qr_session:
        raise HTTPException(status_code=404, detail="二维码会话不存在或已过期")
    if str(qr_session.get("user_id")) != str(current_user.id):
        raise HTTPException(status_code=403, detail="二维码会话不属于当前用户")

    # #1：服务端强制 TTL
    expires_at_str = qr_session.get("expires_at") or ""
    if expires_at_str:
        try:
            exp = datetime.fromisoformat(expires_at_str.replace("Z", "+00:00"))
            if datetime.now(timezone.utc) > exp:
                delete_pending_chaoxing_qr_session(session_id)
                return ResponseModel(code=200, message="success", data={
                    "session_id": session_id, "state": "expired",
                    "message": "超星二维码已超时，请重新获取",
                })
        except Exception:
            pass

    result = await poll_chaoxing_qr_login_session(qr_session)
    if result["state"] == "pending":
        return ResponseModel(code=200, message="success",
                             data={"session_id": session_id, "state": "pending"})
    if result["state"] == "expired":
        delete_pending_chaoxing_qr_session(session_id)
        save_user_chaoxing_status(str(current_user.id), {
            "connected": False, "has_session": False, "auth_mode": "qr",
            "last_test_status": "failed", "last_error": result.get("message", "二维码已失效"),
        })
        return ResponseModel(code=200, message="success", data={
            "session_id": session_id, "state": "expired",
            "message": result.get("message", "二维码已失效"),
        })

    # confirmed — #17：加用户锁，#7：try/finally 保证清理
    bound_session = {
        "cookies": result.get("cookies", []),
        "pcrefer":  qr_session.get("pcrefer"),
        "bound_via": "qr",
    }
    user_id = str(current_user.id)
    async with _get_user_lock(user_id):
        try:
            snapshot = await scrape_chaoxing_snapshot_with_session(bound_session)
            save_chaoxing_session(user_id, bound_session)
            persisted_snapshot = save_user_chaoxing_snapshot(user_id, snapshot)
            status_snapshot = save_user_chaoxing_status(user_id, {
                "connected": True, "has_session": True, "auth_mode": "qr",
                "last_test_at": datetime.now(UTC).isoformat(),
                "last_test_status": "success", "last_error": "",
                "last_sync_at": persisted_snapshot.get("updated_at"),
                "sync_status": "completed" if persisted_snapshot.get("courses") else "idle",
                "account_name":  persisted_snapshot.get("account_name", ""),
                "display_name":  persisted_snapshot.get("display_name", ""),
                "school_name":   persisted_snapshot.get("school_name", ""),
            })
        except Exception as exc:
            raise HTTPException(
                status_code=502,
                detail=f"超星扫码成功，但课程数据抓取失败（{exc}）。请在'测试连接'中重试。"
            )
        finally:
            delete_pending_chaoxing_qr_session(session_id)  # 无论成功失败都清理

    summary = build_chaoxing_summary_from_snapshot(persisted_snapshot, status_snapshot)
    return ResponseModel(code=200, message="success",
                         data={"session_id": session_id, "state": "confirmed", **summary})


@router.post("/chaoxing/test", response_model=ResponseModel)
async def test_chaoxing_connection(current_user: UserResponse = Depends(get_current_user)):
    snapshot, status_snapshot = await _resolve_chaoxing_snapshot_for_user(str(current_user.id))
    summary = build_chaoxing_summary_from_snapshot(snapshot, status_snapshot)
    return ResponseModel(code=200, message="Chaoxing test succeeded", data=summary)


@router.post("/chaoxing/sync", response_model=ResponseModel)
async def sync_chaoxing_catalog(current_user: UserResponse = Depends(get_current_user)):
    raw_snapshot, status_snapshot = await _resolve_chaoxing_snapshot_for_user(str(current_user.id))

    # ── Auto-fetch homework data for each course (#13 修复：记录失败不静默) ──
    homework_data: list[dict] = []
    homework_fetch_error: str = ""
    session_payload = load_chaoxing_session(str(current_user.id))
    if session_payload:
        try:
            homework_data = await scrape_chaoxing_homework_with_session(
                session_payload,
                courses=raw_snapshot.get("courses"),
            )
        except Exception as exc:
            homework_fetch_error = str(exc)
            import logging as _logging
            _logging.getLogger("gateway.chaoxing").warning(
                "超星作业抓取失败 user=%s: %s", current_user.id, exc
            )
    raw_snapshot["homework"] = homework_data

    snapshot = save_user_chaoxing_snapshot(str(current_user.id), raw_snapshot)
    status_snapshot = save_user_chaoxing_status(
        str(current_user.id),
        {
            "connected": True,
            "last_error": "",
            "sync_status": "completed",
            "last_sync_at": snapshot.get("updated_at"),
            "account_name": snapshot.get("account_name", ""),
            "display_name": snapshot.get("display_name", ""),
            "school_name": snapshot.get("school_name", ""),
        },
    )
    summary = build_chaoxing_summary_from_snapshot(snapshot, status_snapshot)

    # ── ETL bridge: Chaoxing courses + homework scores → mastery_records ──
    try:
        courses = snapshot.get("courses") or []
        hw_items = snapshot.get("homework") or []
        # 构建课程得分映射：course_name -> 最佳得分比例
        hw_score_map: dict[str, float] = {}
        hw_count_map: dict[str, int] = {}
        for hw in hw_items:
            cname = hw.get("course_name", "")
            if not cname:
                continue
            hw_count_map[cname] = hw_count_map.get(cname, 0) + 1
            score = hw.get("score")
            full = hw.get("full_score") or 100
            if score is not None:
                try:
                    ratio = float(score) / float(full)
                    hw_score_map[cname] = max(hw_score_map.get(cname, 0), ratio)
                except (ValueError, ZeroDivisionError):
                    pass

        cx_signals: list[dict] = []
        for course in courses:
            course_name = course.get("course_name") or course.get("name") or course.get("title")
            if not course_name:
                continue
            # 优先使用真实成绩；缺少成绩时再回退到参与度信号。
            if course_name in hw_score_map:
                ratio = min(0.96, max(0.04, hw_score_map[course_name]))
                confidence = min(0.85, max(0.20, 0.15 + 0.10 * hw_count_map.get(course_name, 1)))
            else:
                ratio = 0.60
                confidence = 0.35
            cx_signals.append({
                "knowledge_point": course_name,
                "target_score_ratio": ratio,
                "confidence": confidence,
                "difficulty": 0.5,
                "meta_data": {
                    "source": "chaoxing_course_list",
                    "homework_count": hw_count_map.get(course_name, 0),
                    "has_score": course_name in hw_score_map,
                },
            })
        if cx_signals:
            await _apply_mastery_signals(
                student_id=str(current_user.id),
                signals=cx_signals,
                source_type="chaoxing_sync",
                source_id=snapshot.get("account_name") or "chaoxing",
            )
    except Exception:
        pass  # ETL failure must not break sync response

    return ResponseModel(
        code=200,
        message="Chaoxing sync succeeded",
        data={
            **summary,
            "homework_count": len(homework_data),
            "homework_fetch_warning": homework_fetch_error or None,
        },
    )


@router.get("/chaoxing/summary", response_model=ResponseModel)
async def get_chaoxing_summary(current_user: UserResponse = Depends(get_current_user)):
    snapshot = get_user_chaoxing_snapshot(str(current_user.id))
    status_snapshot = get_user_chaoxing_status(str(current_user.id))
    return ResponseModel(
        code=200,
        message="success",
        data=build_chaoxing_summary_from_snapshot(snapshot, status_snapshot),
    )


@router.get("/showcase/application", response_model=ResponseModel)
async def get_application_showcase(_current_user: UserResponse = Depends(get_current_user)):
    return ResponseModel(
        code=200,
        message="success",
        data=await build_application_showcase_payload(),
    )


@router.get("/dingtalk/bindings/me", response_model=ResponseModel)
async def get_my_dingtalk_binding(current_user: UserResponse = Depends(get_current_user)):
    return ResponseModel(
        code=200,
        message="success",
        data=get_user_dingtalk_binding_snapshot(current_user.id),
    )


@router.put("/dingtalk/bindings/me", response_model=ResponseModel)
async def upsert_my_dingtalk_binding(
    payload: DingTalkBindingConfig,
    current_user: UserResponse = Depends(get_current_user),
):
    try:
        record = upsert_user_dingtalk_binding(
            user_id=current_user.id,
            actor_user_id=current_user.id,
            payload=payload.model_dump(),
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    return ResponseModel(code=200, message="DingTalk binding saved", data=record)


@router.delete("/dingtalk/bindings/me", response_model=ResponseModel)
async def delete_my_dingtalk_binding(current_user: UserResponse = Depends(get_current_user)):
    try:
        delete_user_dingtalk_binding(current_user.id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return ResponseModel(code=200, message="DingTalk binding deleted")


@router.post("/dingtalk/bindings/me/test", response_model=ResponseModel)
async def test_my_dingtalk_binding(current_user: UserResponse = Depends(get_current_user)):
    config = _ensure_enabled_robot_binding(resolve_dingtalk_runtime_config(current_user.id))
    result = await deliver_dingtalk_event(
        "test_message",
        {"app_name": "AI Agent Education Platform"},
        config=config,
        user_id=current_user.id,
    )
    if not result["success"]:
        raise HTTPException(status_code=502, detail=result.get("errmsg") or result.get("error"))
    return ResponseModel(code=200, message="DingTalk test sent", data={"result": result})


@router.post("/dingtalk/bindings/me/sync", response_model=ResponseModel)
async def sync_my_dingtalk_binding(current_user: UserResponse = Depends(get_current_user)):
    config = _ensure_enabled_robot_binding(resolve_dingtalk_runtime_config(current_user.id))
    result = await deliver_dingtalk_event(
        "sync_summary",
        await _build_sync_context(),
        config=config,
        user_id=current_user.id,
    )
    if not result["success"]:
        raise HTTPException(status_code=502, detail=result.get("errmsg") or result.get("error"))
    return ResponseModel(code=200, message="DingTalk sync sent", data={"result": result})


@router.get("/dingtalk/bindings/me/logs", response_model=ResponseModel)
async def get_my_dingtalk_binding_logs(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: UserResponse = Depends(get_current_user),
):
    logs = get_dingtalk_delivery_logs(limit=limit, user_id=current_user.id)
    return ResponseModel(code=200, message="success", data={"logs": logs, "total": len(logs)})


@router.get("/dingtalk/bindings/me/auth-url", response_model=ResponseModel)
async def get_my_dingtalk_binding_auth_url(
    redirect_uri: str = Query(..., min_length=1),
    state: str = Query(default="user-console"),
    current_user: UserResponse = Depends(get_current_user),
):
    config = _ensure_enabled_app_binding(resolve_dingtalk_runtime_config(current_user.id))
    auth_url = build_dingtalk_auth_url(
        app_key=config["app_key"],
        redirect_uri=redirect_uri,
        state=state,
    )
    return ResponseModel(code=200, message="success", data={"auth_url": auth_url})


@router.post("/dingtalk/bindings/me/sync/org", response_model=ResponseModel)
async def sync_my_dingtalk_binding_org(current_user: UserResponse = Depends(get_current_user)):
    config = _ensure_enabled_app_binding(resolve_dingtalk_runtime_config(current_user.id))
    return ResponseModel(
        code=200,
        message="organization sync queued",
        data={
            "queued": True,
            "scope": "organization",
            "mode": config.get("mode", "app"),
            "user_id": current_user.id,
        },
    )


@router.get("/dingtalk/bindings/users/{user_id}", response_model=ResponseModel)
async def get_user_dingtalk_binding(
    user_id: str,
    current_user: UserResponse = Depends(get_current_user),
):
    _ensure_admin(current_user)
    _ensure_binding_user_exists(user_id)
    return ResponseModel(
        code=200,
        message="success",
        data=get_user_dingtalk_binding_snapshot(user_id),
    )


@router.put("/dingtalk/bindings/users/{user_id}", response_model=ResponseModel)
async def upsert_user_dingtalk_binding_by_admin(
    user_id: str,
    payload: DingTalkBindingConfig,
    current_user: UserResponse = Depends(get_current_user),
):
    _ensure_admin(current_user)
    _ensure_binding_user_exists(user_id)
    try:
        record = upsert_user_dingtalk_binding(
            user_id=user_id,
            actor_user_id=current_user.id,
            payload=payload.model_dump(),
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return ResponseModel(code=200, message="DingTalk binding saved", data=record)


@router.delete("/dingtalk/bindings/users/{user_id}", response_model=ResponseModel)
async def delete_user_dingtalk_binding_by_admin(
    user_id: str,
    current_user: UserResponse = Depends(get_current_user),
):
    _ensure_admin(current_user)
    _ensure_binding_user_exists(user_id)
    try:
        delete_user_dingtalk_binding(user_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return ResponseModel(code=200, message="DingTalk binding deleted")


@router.post("/dingtalk/bindings/users/{user_id}/test", response_model=ResponseModel)
async def test_user_dingtalk_binding_by_admin(
    user_id: str,
    current_user: UserResponse = Depends(get_current_user),
):
    _ensure_admin(current_user)
    _ensure_binding_user_exists(user_id)
    config = _ensure_enabled_robot_binding(resolve_dingtalk_runtime_config(user_id))
    result = await deliver_dingtalk_event(
        "test_message",
        {"app_name": "AI Agent Education Platform"},
        config=config,
        user_id=user_id,
    )
    if not result["success"]:
        raise HTTPException(status_code=502, detail=result.get("errmsg") or result.get("error"))
    return ResponseModel(code=200, message="DingTalk test sent", data={"result": result})


@router.post("/dingtalk/bindings/users/{user_id}/sync", response_model=ResponseModel)
async def sync_user_dingtalk_binding_by_admin(
    user_id: str,
    current_user: UserResponse = Depends(get_current_user),
):
    _ensure_admin(current_user)
    _ensure_binding_user_exists(user_id)
    config = _ensure_enabled_robot_binding(resolve_dingtalk_runtime_config(user_id))
    result = await deliver_dingtalk_event(
        "sync_summary",
        await _build_sync_context(),
        config=config,
        user_id=user_id,
    )
    if not result["success"]:
        raise HTTPException(status_code=502, detail=result.get("errmsg") or result.get("error"))
    return ResponseModel(code=200, message="DingTalk sync sent", data={"result": result})


@router.get("/dingtalk/bindings/users/{user_id}/logs", response_model=ResponseModel)
async def get_user_dingtalk_binding_logs_by_admin(
    user_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    current_user: UserResponse = Depends(get_current_user),
):
    _ensure_admin(current_user)
    _ensure_binding_user_exists(user_id)
    logs = get_dingtalk_delivery_logs(limit=limit, user_id=user_id)
    return ResponseModel(code=200, message="success", data={"logs": logs, "total": len(logs)})


@router.get("/dingtalk/bindings/users/{user_id}/auth-url", response_model=ResponseModel)
async def get_user_dingtalk_binding_auth_url_by_admin(
    user_id: str,
    redirect_uri: str = Query(..., min_length=1),
    state: str = Query(default="admin-console"),
    current_user: UserResponse = Depends(get_current_user),
):
    _ensure_admin(current_user)
    _ensure_binding_user_exists(user_id)
    config = _ensure_enabled_app_binding(resolve_dingtalk_runtime_config(user_id))
    auth_url = build_dingtalk_auth_url(
        app_key=config["app_key"],
        redirect_uri=redirect_uri,
        state=state,
    )
    return ResponseModel(code=200, message="success", data={"auth_url": auth_url})


@router.post("/dingtalk/bindings/users/{user_id}/sync/org", response_model=ResponseModel)
async def sync_user_dingtalk_binding_org_by_admin(
    user_id: str,
    current_user: UserResponse = Depends(get_current_user),
):
    _ensure_admin(current_user)
    _ensure_binding_user_exists(user_id)
    config = _ensure_enabled_app_binding(resolve_dingtalk_runtime_config(user_id))
    return ResponseModel(
        code=200,
        message="organization sync queued",
        data={
            "queued": True,
            "scope": "organization",
            "mode": config.get("mode", "app"),
            "user_id": user_id,
        },
    )


@router.post("/dingtalk/app/auth/exchange", response_model=ResponseModel)
async def exchange_dingtalk_app_auth_code(
    payload: DingTalkAuthExchangeRequest,
    current_user: UserResponse = Depends(get_current_user),
):
    config = _ensure_dingtalk_app_config()
    identity = await exchange_auth_code_for_user_identity(
        app_key=config["app_key"],
        app_secret=config["app_secret"],
        code=payload.code,
    )
    binding = bind_dingtalk_identity(
        union_id=identity["union_id"],
        open_id=identity.get("open_id", ""),
        platform_user_id=current_user.id,
        actor_user_id=current_user.id,
        profile=identity,
    )
    platform_tokens = await _build_platform_tokens_for_user(current_user.id)
    return ResponseModel(
        code=200,
        message="success",
        data={
            "binding": binding,
            "platform_tokens": platform_tokens,
        },
    )


@router.post("/dingtalk/app/login/exchange", response_model=ResponseModel)
async def login_with_dingtalk_app_auth_code(payload: DingTalkAuthExchangeRequest):
    config = _ensure_dingtalk_app_config()
    identity = await exchange_auth_code_for_user_identity(
        app_key=config["app_key"],
        app_secret=config["app_secret"],
        code=payload.code,
    )
    platform_user_id = get_platform_user_by_union_id(identity["union_id"])
    if not platform_user_id:
        return ResponseModel(
            code=200,
            message="binding_required",
            data={
                "binding_required": True,
                "identity": identity,
            },
        )

    binding = get_bound_identity_for_user(platform_user_id)
    platform_tokens = await _build_platform_tokens_for_user(platform_user_id)
    return ResponseModel(
        code=200,
        message="success",
        data={
            "binding_required": False,
            "binding": binding,
            "platform_tokens": platform_tokens,
        },
    )


@router.get("/dingtalk/app/identities", response_model=ResponseModel)
async def list_dingtalk_app_identities(current_user: UserResponse = Depends(get_current_user)):
    _ensure_admin(current_user)
    return ResponseModel(code=200, message="success", data={"items": list_identity_bindings()})


@router.put("/dingtalk/app/identities/users/{user_id}", response_model=ResponseModel)
async def bind_dingtalk_identity_for_user(
    user_id: str,
    payload: DingTalkIdentityBindRequest,
    current_user: UserResponse = Depends(get_current_user),
):
    _ensure_admin(current_user)
    _ensure_binding_user_exists(user_id)
    record = bind_dingtalk_identity(
        union_id=payload.union_id,
        open_id=payload.open_id,
        platform_user_id=user_id,
        actor_user_id=current_user.id,
        profile=payload.profile,
    )
    return ResponseModel(code=200, message="success", data=record)


@router.get("/dingtalk/app/status", response_model=ResponseModel)
async def get_dingtalk_app_status():
    snapshot = get_platform_snapshot("dingtalk")
    org_snapshot = get_org_snapshot()
    return ResponseModel(
        code=200,
        message="success",
        data={
            "mode": snapshot.get("mode", "robot"),
            "connected": bool(snapshot.get("connected", False) and snapshot.get("mode") == "app"),
            "app_key": snapshot.get("app_key", ""),
            "corp_id": snapshot.get("corp_id", ""),
            "agent_id": snapshot.get("agent_id", ""),
            "callback_url": snapshot.get("callback_url", ""),
            "has_event_token": bool(snapshot.get("event_token")),
            "has_aes_key": bool(snapshot.get("aes_key")),
            "identity_binding_count": len(list_identity_bindings()),
            "department_count": len(org_snapshot.get("departments", [])),
            "user_count": len(org_snapshot.get("users", [])),
            "org_synced_at": org_snapshot.get("updated_at"),
        },
    )


@router.get("/dingtalk/app/callback/logs", response_model=ResponseModel)
async def get_dingtalk_app_callback_logs(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: UserResponse = Depends(get_current_user),
):
    _ensure_admin(current_user)
    return ResponseModel(
        code=200,
        message="success",
        data={"items": list_callback_event_logs(limit=limit)},
    )


@router.get("/dingtalk/app/auth-url", response_model=ResponseModel)
async def get_dingtalk_app_auth_url(
    redirect_uri: str = Query(..., min_length=1),
    state: str = Query(default="admin-console"),
):
    config = _ensure_dingtalk_app_config()
    auth_url = build_dingtalk_auth_url(
        app_key=config["app_key"],
        redirect_uri=redirect_uri,
        state=state,
    )
    return ResponseModel(
        code=200,
        message="success",
        data={"auth_url": auth_url},
    )


@router.post("/dingtalk/app/callback/events")
async def receive_dingtalk_app_callback(
    request: Request,
    payload: dict[str, Any] = Body(default_factory=dict),
):
    config = _ensure_dingtalk_app_config()
    signature = request.query_params.get("signature", "")
    timestamp = request.query_params.get("timestamp", "")
    nonce = request.query_params.get("nonce", "")
    encrypted = payload.get("encrypt")

    if encrypted and signature and timestamp and nonce:
        expected = verify_callback_signature(
            token=config.get("event_token", ""),
            timestamp=timestamp,
            nonce=nonce,
            encrypted=encrypted,
        )
        if expected != signature:
            raise HTTPException(status_code=400, detail="Invalid callback signature")

        decrypted_raw = decrypt_callback_payload(
            encrypted,
            aes_key=config.get("aes_key", ""),
            owner_key=_callback_owner_key(config),
        )
        append_callback_event_log({"raw": decrypted_raw})
        event_payload = decrypted_raw
        if '"check_url"' in decrypted_raw or '"CHECK_URL"' in decrypted_raw:
            encrypted_response = encrypt_callback_payload(
                "success",
                aes_key=config.get("aes_key", ""),
                owner_key=_callback_owner_key(config),
            )
            return {
                "msg_signature": verify_callback_signature(
                    token=config.get("event_token", ""),
                    timestamp=timestamp,
                    nonce=nonce,
                    encrypted=encrypted_response,
                ),
                "encrypt": encrypted_response,
                "timeStamp": timestamp,
                "nonce": nonce,
            }

        encrypted_response = encrypt_callback_payload(
            "success",
            aes_key=config.get("aes_key", ""),
            owner_key=_callback_owner_key(config),
        )
        return {
            "msg_signature": verify_callback_signature(
                token=config.get("event_token", ""),
                timestamp=timestamp,
                nonce=nonce,
                encrypted=encrypted_response,
            ),
            "encrypt": encrypted_response,
            "timeStamp": timestamp,
            "nonce": nonce,
        }

    event_type = payload.get("EventType") or payload.get("eventType") or payload.get("type") or ""
    challenge = payload.get("challenge") or payload.get("Challenge") or ""
    append_callback_event_log({"event_type": event_type, "challenge": challenge, "raw": payload})
    return ResponseModel(
        code=200,
        message="callback received",
        data={
            "handled": bool(event_type),
            "event_type": event_type,
            "challenge": challenge,
            "message": "Enterprise app callback processed.",
        },
    )


@router.post("/dingtalk/app/sync/org", response_model=ResponseModel)
async def sync_dingtalk_organization(current_user: UserResponse = Depends(get_current_user)):
    config = _ensure_dingtalk_app_config()
    _ensure_admin(current_user)
    sync_result = await sync_dingtalk_departments_and_users(
        app_key=config["app_key"],
        app_secret=config["app_secret"],
    )
    snapshot = save_org_snapshot(
        departments=sync_result.get("departments", []),
        users=sync_result.get("users", []),
        actor_user_id=current_user.id,
    )
    return ResponseModel(
        code=200,
        message="organization sync completed",
        data={
            "queued": False,
            "scope": "organization",
            "mode": config.get("mode", "app"),
            "department_count": len(snapshot.get("departments", [])),
            "user_count": len(snapshot.get("users", [])),
            "updated_at": snapshot.get("updated_at"),
        },
    )


# ── DingTalk JSAPI ticket (H5微应用嵌入支持) ────────────────────────────────────

@router.get("/dingtalk/jsapi/ticket", response_model=ResponseModel)
async def get_dingtalk_jsapi_ticket(
    url: str = Query(..., description="当前页面完整 URL（window.location.href）"),
    current_user: UserResponse = Depends(get_current_user),
):
    """Generate a signed dd.config() payload for DingTalk H5 micro-app embedding.

    The frontend composable calls this endpoint once per page load, then passes
    the returned fields directly to ``dd.config()``.  This lets DingTalk verify
    that the page is authorised to use JSAPI capabilities such as
    ``biz.navigation.setTitle``, ``biz.util.scan``, and ``requestAuthCode``.

    Returns:
        agentId, corpId, timeStamp, nonceStr, signature
    """
    config = platform_configs.get("dingtalk_app") or {}
    app_key = config.get("app_key") or ""
    app_secret = config.get("app_secret") or ""
    corp_id = config.get("corp_id") or ""

    if not app_key or not app_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="钉钉企业应用尚未配置（缺少 app_key / app_secret）",
        )

    try:
        ticket_config = await get_jsapi_config(
            app_key=app_key,
            app_secret=app_secret,
            corp_id=corp_id,
            url=url,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"获取钉钉 JSAPI ticket 失败：{exc}",
        ) from exc

    return ResponseModel(
        code=200,
        message="jsapi ticket generated",
        data=ticket_config,
    )


# ── DingTalk群组课程自动导入 ──────────────────────────────────────────────────

from services.adapt.gateway.dingtalk_group_courses import (
    fetch_dingtalk_org_groups,
    extract_subject_from_group_name,
    import_courses_from_dingtalk_groups,
)


class DingTalkGroupImportRequest(BaseModel):
    import_members: bool = True


@router.get("/dingtalk/groups", response_model=ResponseModel)
async def list_dingtalk_groups(current_user: UserResponse = Depends(get_current_user)):
    """List all org managed DingTalk group chats with extracted subject metadata."""
    config = _ensure_dingtalk_app_config()
    try:
        raw_groups = await fetch_dingtalk_org_groups(
            app_key=config["app_key"],
            app_secret=config["app_secret"],
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"获取钉钉群列表失败: {exc}") from exc

    enriched = []
    for g in raw_groups:
        name = g.get("title") or g.get("name") or ""
        meta = extract_subject_from_group_name(name)
        enriched.append({
            "chat_id": g.get("openConversationId") or g.get("chat_id") or "",
            "name": name,
            "owner": g.get("owner") or g.get("ownerUserId") or "",
            "member_count": g.get("memberCount") or g.get("all_member_count") or 0,
            "subject_detected": meta["subject"],
            "semester": meta["semester"],
            "can_import": meta["subject"] is not None,
        })

    return ResponseModel(
        code=200,
        message="success",
        data={"groups": enriched, "total": len(enriched)},
    )


@router.post("/dingtalk/groups/preview", response_model=ResponseModel)
async def preview_dingtalk_group_import(current_user: UserResponse = Depends(get_current_user)):
    """Dry-run: show what courses would be created from group names."""
    config = _ensure_dingtalk_app_config()
    try:
        raw_groups = await fetch_dingtalk_org_groups(
            app_key=config["app_key"],
            app_secret=config["app_secret"],
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"获取钉钉群列表失败: {exc}") from exc

    preview = []
    for g in raw_groups:
        name = g.get("title") or g.get("name") or ""
        meta = extract_subject_from_group_name(name)
        preview.append({
            "group_name": name,
            "subject": meta["subject"],
            "semester": meta["semester"],
            "would_import": meta["subject"] is not None,
        })

    importable = [p for p in preview if p["would_import"]]
    return ResponseModel(
        code=200,
        message="preview only — no data written",
        data={
            "preview": preview,
            "importable_count": len(importable),
            "skip_count": len(preview) - len(importable),
        },
    )


@router.post("/dingtalk/groups/import", response_model=ResponseModel)
async def import_dingtalk_group_courses(
    body: DingTalkGroupImportRequest = Body(default_factory=DingTalkGroupImportRequest),
    current_user: UserResponse = Depends(get_current_user),
):
    """Import DingTalk groups as courses/classes.

    Requires enterprise app mode. Extracts subject from group name,
    creates class records, and optionally imports group members as students.
    Admin only.
    """
    _ensure_admin(current_user)
    config = _ensure_dingtalk_app_config()

    async with AsyncSessionLocal() as session:
        try:
            result = await import_courses_from_dingtalk_groups(
                app_key=config["app_key"],
                app_secret=config["app_secret"],
                session=session,
                created_by=current_user.username,
                import_members=body.import_members,
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"导入失败: {exc}") from exc

    return ResponseModel(
        code=200,
        message=f"导入完成: 新建 {result['created']} 个课程, 更新 {result['updated']} 个, 跳过 {result['skipped']} 个",
        data=result,
    )


# ── 作业收集卡片 & 批量反馈卡片 ──────────────────────────────────────────────

from services.adapt.gateway.notifier import (
    notify_homework_collection_card,
    notify_batch_review_summary,
)


class HomeworkCollectionCardRequest(BaseModel):
    course_name: str = ""
    homework_title: str = "新作业"
    teacher_name: str = ""
    description: str = "请按时提交作业，AI 将自动批改并反馈到群里。"
    deadline: str = ""


class BatchReviewSummaryRequest(BaseModel):
    course_name: str = ""
    class_id: str | None = None


@router.post("/dingtalk/card/homework-collection", response_model=ResponseModel)
async def send_homework_collection_card(
    body: HomeworkCollectionCardRequest,
    current_user: UserResponse = Depends(get_current_user),
):
    """Send an ActionCard to the DingTalk group inviting students to submit homework.

    Flow: teacher triggers this -> card appears in group -> student taps button ->
    browser opens platform upload page -> student submits -> AI grades ->
    review result card is auto-pushed back to the group.
    """
    result = await notify_homework_collection_card(
        {
            "course_name": body.course_name,
            "homework_title": body.homework_title,
            "teacher_name": body.teacher_name or current_user.username,
            "description": body.description,
            "deadline": body.deadline or "详见平台",
        },
        user_id=current_user.id,
    )
    if not result.get("sent"):
        raise HTTPException(
            status_code=502,
            detail=f"发送失败: {result.get('reason', 'unknown')}",
        )
    return ResponseModel(
        code=200,
        message="作业收集卡片已发送到钉钉群",
        data=result,
    )


@router.post("/dingtalk/card/batch-review-summary", response_model=ResponseModel)
async def send_batch_review_summary_card(
    body: BatchReviewSummaryRequest,
    current_user: UserResponse = Depends(get_current_user),
):
    """Send a batch grading summary ActionCard to the DingTalk group.

    Aggregates all reviews for a course/class: avg/max/min scores,
    common issues, and deep-link buttons to view reports.
    """
    course_filter = body.course_name
    class_id = body.class_id

    async with AsyncSessionLocal() as session:
        from sqlalchemy import text

        where = "WHERE 1=1"
        params: dict[str, Any] = {}
        if course_filter:
            where += " AND course = :course"
            params["course"] = course_filter
        if class_id:
            where += " AND student_id IN (SELECT student_id FROM class_students WHERE class_id = :class_id)"
            params["class_id"] = class_id

        row = await session.execute(
            text(f"""
                SELECT
                    COUNT(*) AS cnt,
                    COALESCE(AVG(score), 0) AS avg_s,
                    COALESCE(MAX(score), 0) AS max_s,
                    COALESCE(MIN(score), 0) AS min_s
                FROM homework_reviews
                {where}
            """),
            params,
        )
        stats = row.fetchone()

        total_hw = await session.execute(
            text(f"SELECT COUNT(*) FROM homework {where.replace('course', 'course')}"),
            {k: v for k, v in params.items() if k != "class_id"},
        )
        total_count = total_hw.scalar() or 0

        issues_row = await session.execute(
            text(f"""
                SELECT issues_json
                FROM homework_reviews
                {where} AND issues_json IS NOT NULL
                ORDER BY created_at DESC LIMIT 50
            """),
            params,
        )
        import json as _json
        issue_counter: dict[str, int] = {}
        for (issues_raw,) in issues_row.fetchall():
            try:
                items = _json.loads(issues_raw) if isinstance(issues_raw, str) else issues_raw
            except Exception:
                continue
            if not isinstance(items, list):
                continue
            for item in items:
                if not item.get("is_correct", True):
                    kp = item.get("knowledge_point") or item.get("topic") or "其他"
                    issue_counter[kp] = issue_counter.get(kp, 0) + 1
        common_issues = [k for k, _ in sorted(issue_counter.items(), key=lambda x: -x[1])[:5]]

    result = await notify_batch_review_summary(
        {
            "course_name": course_filter or "全部课程",
            "class_id": class_id,
            "reviewed_count": stats[0] if stats else 0,
            "total_count": total_count,
            "avg_score": round(float(stats[1]), 1) if stats else 0,
            "max_score": round(float(stats[2]), 1) if stats else 0,
            "min_score": round(float(stats[3]), 1) if stats else 0,
            "common_issues": common_issues,
        },
        user_id=current_user.id,
    )
    if not result.get("sent"):
        raise HTTPException(
            status_code=502,
            detail=f"发送失败: {result.get('reason', 'unknown')}",
        )
    return ResponseModel(
        code=200,
        message="批改汇总卡片已发送到钉钉群",
        data=result,
    )
