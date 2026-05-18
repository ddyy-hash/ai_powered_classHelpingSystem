from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def normalize_loaded_models(models: Iterable[Any] | None) -> List[str]:
    normalized: List[str] = []
    seen = set()
    for item in models or []:
        value = str(item)
        if value and value not in seen:
            normalized.append(value)
            seen.add(value)
    return normalized


def build_runtime_registry(
    *,
    recommended_model: str,
    actual_model: str | None = None,
    requested_device: str | None = None,
    actual_device: str | None = None,
    initialized: bool = False,
    loaded_models: Iterable[Any] | None = None,
    fallback_reason: str | None = None,
    last_preload_at: str | None = None,
    last_error: str | None = None,
    engine: str,
    capabilities: Iterable[str] | None = None,
    extras: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    effective_loaded = normalize_loaded_models(loaded_models)
    registry: Dict[str, Any] = {
        "recommended_model": recommended_model,
        "actual_model": actual_model or (effective_loaded[0] if effective_loaded else None),
        "requested_device": requested_device or "cpu",
        "actual_device": actual_device or requested_device or "cpu",
        "initialized": bool(initialized),
        "loaded_models": effective_loaded,
        "fallback_reason": fallback_reason,
        "last_preload_at": last_preload_at,
        "last_error": last_error,
        "engine": engine,
        "capabilities": list(capabilities or []),
    }
    registry["model_name"] = registry["recommended_model"]
    registry["active_model"] = registry["actual_model"]
    registry["device"] = registry["actual_device"]
    if extras:
        registry.update(extras)
    return registry
