from __future__ import annotations

from typing import Any, Dict

from services.knowledge.research.adapters import build_research_runtime_profile


EMBEDDING_MODEL_DIMENSIONS = {
    "BAAI/bge-m3": 1024,
}


def build_embedding_runtime_settings(
    query: str,
    *,
    has_image: bool = False,
) -> Dict[str, Any]:
    profile = build_research_runtime_profile(query, has_image=has_image)
    model_name = profile["embedding_model"]

    return {
        "route": profile["route"],
        "model_name": model_name,
        "dimension": EMBEDDING_MODEL_DIMENSIONS.get(model_name, 384),
        "batch_size": 16 if profile["route"] in {"global", "precise", "fast"} else 12,
        "max_length": 8192 if model_name == "BAAI/bge-m3" else 512,
        "device_hint": "cuda",
        "use_raptor": profile["use_raptor"],
    }


def build_rerank_runtime_settings(
    query: str,
    *,
    has_image: bool = False,
) -> Dict[str, Any]:
    profile = build_research_runtime_profile(query, has_image=has_image)
    model_name = profile["reranker_model"]

    return {
        "route": profile["route"],
        "model_name": model_name,
        "batch_size": 12 if profile["route"] in {"precise", "global"} else 24,
        "device_hint": "cuda",
        "use_colbert": profile["precise_retriever_enabled"],
    }
