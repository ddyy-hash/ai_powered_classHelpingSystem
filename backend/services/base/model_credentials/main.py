from __future__ import annotations

import asyncio
import uuid
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy import Boolean, Column, DateTime, String, Text, UniqueConstraint, select
from sqlalchemy.dialects.postgresql import UUID

from common.database.postgresql import AsyncSessionLocal, Base, async_engine
from common.models.response import ResponseModel
from common.models.response import UserResponse
from services.base.auth.main import User, get_current_user
from services.base.model_credentials.crypto import decrypt_api_key, encrypt_api_key, mask_api_key
from services.base.model_credentials.providers import (
    get_provider_defaults,
    get_supported_providers,
    is_supported_provider,
)

router = APIRouter(prefix="/model-credentials", tags=["Model Credentials"])
_table_ready = False
_table_lock = asyncio.Lock()


class UserModelCredential(Base):
    __tablename__ = "user_model_credentials"
    __table_args__ = (UniqueConstraint("user_id", "provider", name="uq_user_model_credentials"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(64), nullable=False, index=True)
    provider = Column(String(32), nullable=False, index=True)
    api_key_encrypted = Column(Text, nullable=False)
    api_key_masked = Column(String(64), nullable=False)
    base_url = Column(String(500))
    default_model = Column(String(128))
    is_active = Column(Boolean, default=True, nullable=False)
    created_by = Column(String(64))
    updated_by = Column(String(64))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CredentialUpsertRequest(BaseModel):
    api_key: Optional[str] = Field(default=None)
    base_url: Optional[str] = Field(default=None)
    default_model: Optional[str] = Field(default=None)
    is_active: bool = Field(default=True)


def should_bootstrap_admin_default(
    *,
    current_user: UserResponse,
    provider: str,
    has_record: bool,
    system_api_key: str | None,
) -> bool:
    return (
        current_user.role == "admin"
        and provider == "kimi"
        and not has_record
        and bool((system_api_key or "").strip())
    )


async def ensure_model_credentials_table() -> None:
    global _table_ready
    if _table_ready:
        return

    async with _table_lock:
        if _table_ready:
            return
        async with async_engine.begin() as conn:
            await conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS user_model_credentials (
                        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                        user_id VARCHAR(64) NOT NULL,
                        provider VARCHAR(32) NOT NULL,
                        api_key_encrypted TEXT NOT NULL,
                        api_key_masked VARCHAR(64) NOT NULL,
                        base_url VARCHAR(500),
                        default_model VARCHAR(128),
                        is_active BOOLEAN DEFAULT TRUE,
                        created_by VARCHAR(64),
                        updated_by VARCHAR(64),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        CONSTRAINT uq_user_model_credentials UNIQUE (user_id, provider)
                    )
                    """
                )
            )
        _table_ready = True


def _ensure_supported_provider(provider: str) -> str:
    normalized = (provider or "").strip().lower()
    if not is_supported_provider(normalized):
        raise HTTPException(status_code=400, detail="Unsupported provider")
    return normalized


def _ensure_admin(current_user: UserResponse) -> None:
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")


def _serialize_record(record: UserModelCredential | None, provider: str) -> dict[str, Any]:
    defaults = get_provider_defaults(provider)
    if record is None:
        return {
            "provider": provider,
            "label": defaults["label"],
            "has_key": bool(defaults.get("api_key")),
            "masked_key": mask_api_key(defaults.get("api_key")),
            "base_url": defaults.get("base_url"),
            "default_model": defaults.get("default_model"),
            "is_active": False,
            "source": "system" if defaults.get("api_key") else "none",
            "updated_at": None,
            "updated_by": None,
        }

    return {
        "provider": provider,
        "label": defaults["label"],
        "has_key": True,
        "masked_key": record.api_key_masked,
        "base_url": record.base_url or defaults.get("base_url"),
        "default_model": record.default_model or defaults.get("default_model"),
        "is_active": record.is_active,
        "source": "user",
        "updated_at": record.updated_at.isoformat() if record.updated_at else None,
        "updated_by": record.updated_by,
    }


async def _get_record(user_id: str, provider: str) -> UserModelCredential | None:
    await ensure_model_credentials_table()
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(UserModelCredential).where(
                UserModelCredential.user_id == user_id,
                UserModelCredential.provider == provider,
            )
        )
        return result.scalar_one_or_none()


async def _bootstrap_admin_default_bindings(current_user: UserResponse) -> None:
    defaults = get_provider_defaults("kimi")
    existing = await _get_record(current_user.id, "kimi")
    if not should_bootstrap_admin_default(
        current_user=current_user,
        provider="kimi",
        has_record=existing is not None,
        system_api_key=defaults.get("api_key"),
    ):
        return

    await _upsert_record(
        target_user_id=current_user.id,
        actor_user_id=current_user.id,
        provider="kimi",
        payload=CredentialUpsertRequest(
            api_key=defaults.get("api_key"),
            base_url=defaults.get("base_url"),
            default_model=defaults.get("default_model"),
            is_active=True,
        ),
    )


async def list_credentials_for_user(user_id: str) -> list[dict[str, Any]]:
    await ensure_model_credentials_table()
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(UserModelCredential).where(UserModelCredential.user_id == user_id)
        )
        records = {item.provider: item for item in result.scalars().all()}

    return [_serialize_record(records.get(provider), provider) for provider in get_supported_providers()]


async def get_active_runtime_credentials_for_user(user_id: str | None) -> dict[str, dict[str, Any]]:
    if not user_id:
        return {}
    await ensure_model_credentials_table()

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(UserModelCredential).where(
                UserModelCredential.user_id == user_id,
                UserModelCredential.is_active.is_(True),
            )
        )
        records = result.scalars().all()

    credentials: dict[str, dict[str, Any]] = {}
    for record in records:
        credentials[record.provider] = {
            "api_key": decrypt_api_key(record.api_key_encrypted),
            "base_url": record.base_url,
            "default_model": record.default_model,
        }
    return credentials


async def _upsert_record(
    *,
    target_user_id: str,
    actor_user_id: str,
    provider: str,
    payload: CredentialUpsertRequest,
) -> dict[str, Any]:
    await ensure_model_credentials_table()
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(UserModelCredential).where(
                UserModelCredential.user_id == target_user_id,
                UserModelCredential.provider == provider,
            )
        )
        record = result.scalar_one_or_none()

        api_key = (payload.api_key or "").strip()

        if record is None:
            if not api_key:
                raise HTTPException(status_code=400, detail="API key is required for a new binding")

            record = UserModelCredential(
                user_id=target_user_id,
                provider=provider,
                api_key_encrypted=encrypt_api_key(api_key),
                api_key_masked=mask_api_key(api_key),
                base_url=(payload.base_url or "").strip() or None,
                default_model=(payload.default_model or "").strip() or None,
                is_active=payload.is_active,
                created_by=actor_user_id,
                updated_by=actor_user_id,
            )
            session.add(record)
        else:
            if api_key:
                record.api_key_encrypted = encrypt_api_key(api_key)
                record.api_key_masked = mask_api_key(api_key)
            record.base_url = (payload.base_url or "").strip() or None
            record.default_model = (payload.default_model or "").strip() or None
            record.is_active = payload.is_active
            record.updated_by = actor_user_id
            record.updated_at = datetime.utcnow()

        await session.commit()
        await session.refresh(record)

    return _serialize_record(record, provider)


async def _delete_record(user_id: str, provider: str) -> None:
    await ensure_model_credentials_table()
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(UserModelCredential).where(
                UserModelCredential.user_id == user_id,
                UserModelCredential.provider == provider,
            )
        )
        record = result.scalar_one_or_none()
        if record is None:
            raise HTTPException(status_code=404, detail="Credential binding not found")
        await session.delete(record)
        await session.commit()


async def _list_manageable_users() -> list[dict[str, Any]]:
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User).order_by(User.created_at.desc()))
        users = result.scalars().all()

    return [
        {
            "id": str(user.id),
            "username": user.username,
            "email": user.email,
            "role": user.role,
            "status": user.status,
        }
        for user in users
    ]


async def _ensure_user_exists(user_id: str) -> None:
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User).where(User.id == user_id))
        if result.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="User not found")


@router.get("/me", response_model=ResponseModel)
async def get_my_model_credentials(current_user: UserResponse = Depends(get_current_user)):
    await _bootstrap_admin_default_bindings(current_user)
    return ResponseModel(code=200, message="success", data={"items": await list_credentials_for_user(current_user.id)})


@router.put("/me/{provider}", response_model=ResponseModel)
async def upsert_my_model_credential(
    provider: str,
    payload: CredentialUpsertRequest,
    current_user: UserResponse = Depends(get_current_user),
):
    normalized_provider = _ensure_supported_provider(provider)
    record = await _upsert_record(
        target_user_id=current_user.id,
        actor_user_id=current_user.id,
        provider=normalized_provider,
        payload=payload,
    )
    return ResponseModel(code=200, message="Credential saved", data=record)


@router.delete("/me/{provider}", response_model=ResponseModel)
async def delete_my_model_credential(provider: str, current_user: UserResponse = Depends(get_current_user)):
    normalized_provider = _ensure_supported_provider(provider)
    await _delete_record(current_user.id, normalized_provider)
    return ResponseModel(code=200, message="Credential deleted")


@router.get("/users", response_model=ResponseModel)
async def list_model_credential_users(current_user: UserResponse = Depends(get_current_user)):
    _ensure_admin(current_user)
    return ResponseModel(code=200, message="success", data={"items": await _list_manageable_users()})


@router.get("/users/{user_id}", response_model=ResponseModel)
async def get_user_model_credentials(user_id: str, current_user: UserResponse = Depends(get_current_user)):
    _ensure_admin(current_user)
    await _ensure_user_exists(user_id)
    return ResponseModel(code=200, message="success", data={"items": await list_credentials_for_user(user_id)})


@router.put("/users/{user_id}/{provider}", response_model=ResponseModel)
async def upsert_user_model_credential(
    user_id: str,
    provider: str,
    payload: CredentialUpsertRequest,
    current_user: UserResponse = Depends(get_current_user),
):
    _ensure_admin(current_user)
    await _ensure_user_exists(user_id)
    normalized_provider = _ensure_supported_provider(provider)
    record = await _upsert_record(
        target_user_id=user_id,
        actor_user_id=current_user.id,
        provider=normalized_provider,
        payload=payload,
    )
    return ResponseModel(code=200, message="Credential saved", data=record)


@router.delete("/users/{user_id}/{provider}", response_model=ResponseModel)
async def delete_user_model_credential(
    user_id: str,
    provider: str,
    current_user: UserResponse = Depends(get_current_user),
):
    _ensure_admin(current_user)
    await _ensure_user_exists(user_id)
    normalized_provider = _ensure_supported_provider(provider)
    await _delete_record(user_id, normalized_provider)
    return ResponseModel(code=200, message="Credential deleted")
