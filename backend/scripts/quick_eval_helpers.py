from __future__ import annotations

from typing import Iterable

from services.knowledge.research.runtime import (
    build_embedding_runtime_settings,
    build_rerank_runtime_settings,
)


def build_research_probe_report(items: Iterable[dict]) -> dict:
    normalized_items = []

    for item in items:
        query = item.get("query", "")
        has_image = bool(item.get("has_image", False))
        embedding_runtime = build_embedding_runtime_settings(query, has_image=has_image)
        rerank_runtime = build_rerank_runtime_settings(query, has_image=has_image)

        normalized_items.append(
            {
                "query": query,
                "has_image": has_image,
                "route": embedding_runtime["route"],
                "embedding_model": embedding_runtime["model_name"],
                "embedding_dimension": embedding_runtime["dimension"],
                "reranker_model": rerank_runtime["model_name"],
                "vlm_model": "Qwen/Qwen2.5-VL-7B-Instruct-AWQ" if has_image else None,
                "use_raptor": embedding_runtime["use_raptor"],
                "use_colbert": rerank_runtime["use_colbert"],
            }
        )

    return {
        "total_queries": len(normalized_items),
        "items": normalized_items,
    }
