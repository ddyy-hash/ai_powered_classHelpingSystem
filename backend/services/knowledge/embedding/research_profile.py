from __future__ import annotations

from typing import Any, Dict

from services.knowledge.research.runtime import build_embedding_runtime_settings


def _fallback_settings() -> Dict[str, Any]:
    return {
        "EMBEDDING_MODEL": "sentence-transformers/all-MiniLM-L6-v2",
        "EMBEDDING_DIMENSION": 384,
        "EMBEDDING_BATCH_SIZE": 64,
        "EMBEDDING_MAX_LENGTH": 512,
        "EMBEDDING_DEVICE": "cpu",
    }


def resolve_embedding_request_profile(query: str | None = None, *, has_image: bool = False) -> Dict[str, Any]:
    if query:
        return build_embedding_runtime_settings(query, has_image=has_image)

    defaults = _fallback_settings()
    try:
        from common.core.config import settings

        defaults = {
            "EMBEDDING_MODEL": settings.EMBEDDING_MODEL,
            "EMBEDDING_DIMENSION": settings.EMBEDDING_DIMENSION,
            "EMBEDDING_BATCH_SIZE": settings.EMBEDDING_BATCH_SIZE,
            "EMBEDDING_MAX_LENGTH": settings.EMBEDDING_MAX_LENGTH,
            "EMBEDDING_DEVICE": settings.EMBEDDING_DEVICE,
        }
    except Exception:
        pass

    return {
        "route": "default",
        "model_name": defaults["EMBEDDING_MODEL"],
        "dimension": defaults["EMBEDDING_DIMENSION"],
        "batch_size": defaults["EMBEDDING_BATCH_SIZE"],
        "max_length": defaults["EMBEDDING_MAX_LENGTH"],
        "device_hint": defaults["EMBEDDING_DEVICE"],
        "use_raptor": False,
    }
