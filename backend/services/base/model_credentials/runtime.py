from __future__ import annotations

from contextvars import ContextVar
from typing import Any

from services.base.model_credentials.providers import get_provider_defaults


_request_user_id: ContextVar[str | None] = ContextVar("request_user_id", default=None)
_request_credentials: ContextVar[dict[str, dict[str, Any]]] = ContextVar(
    "request_model_credentials",
    default={},
)


def set_request_model_credentials_context(
    *,
    user_id: str | None,
    credentials: dict[str, dict[str, Any]],
) -> None:
    _request_user_id.set(user_id)
    _request_credentials.set(credentials)


def clear_request_model_credentials_context() -> None:
    _request_user_id.set(None)
    _request_credentials.set({})


def get_request_user_id() -> str | None:
    return _request_user_id.get()


def get_request_model_credentials() -> dict[str, dict[str, Any]]:
    return _request_credentials.get()


def resolve_provider_runtime_settings(
    provider: str,
    *,
    explicit_api_key: str | None = None,
    explicit_base_url: str | None = None,
    explicit_model: str | None = None,
    env_defaults: dict[str, Any] | None = None,
) -> dict[str, Any]:
    defaults = env_defaults or get_provider_defaults(provider)
    bound = get_request_model_credentials().get(provider, {})

    if explicit_api_key or explicit_base_url or explicit_model:
        return {
            "provider": provider,
            "api_key": explicit_api_key or bound.get("api_key") or defaults.get("api_key"),
            "base_url": explicit_base_url or bound.get("base_url") or defaults.get("base_url"),
            "default_model": explicit_model or bound.get("default_model") or defaults.get("default_model"),
            "source": "explicit",
        }

    if bound.get("api_key"):
        return {
            "provider": provider,
            "api_key": bound.get("api_key"),
            "base_url": bound.get("base_url") or defaults.get("base_url"),
            "default_model": bound.get("default_model") or defaults.get("default_model"),
            "source": "user",
        }

    return {
        "provider": provider,
        "api_key": defaults.get("api_key"),
        "base_url": defaults.get("base_url"),
        "default_model": defaults.get("default_model"),
        "source": "system" if defaults.get("api_key") else "none",
    }
