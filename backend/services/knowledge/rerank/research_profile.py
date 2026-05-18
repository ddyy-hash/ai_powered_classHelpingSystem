from __future__ import annotations

from typing import Any, Dict

from services.knowledge.research.runtime import build_rerank_runtime_settings


def _fallback_settings() -> Dict[str, Any]:
    return {
        "CROSS_ENCODER_MODEL": "cross-encoder/ms-marco-MiniLM-L-6-v2",
    }


def resolve_rerank_request_profile(query: str | None = None, *, has_image: bool = False) -> Dict[str, Any]:
    if query:
        return build_rerank_runtime_settings(query, has_image=has_image)

    defaults = _fallback_settings()
    try:
        from common.core.config import settings

        defaults = {
            "CROSS_ENCODER_MODEL": settings.CROSS_ENCODER_MODEL,
        }
    except Exception:
        pass

    return {
        "route": "default",
        "model_name": defaults["CROSS_ENCODER_MODEL"],
        "batch_size": 32,
        "device_hint": "cpu",
        "use_colbert": False,
    }
