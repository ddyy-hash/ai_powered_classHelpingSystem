from __future__ import annotations

from typing import Any, Dict

from common.core.config import settings
from services.knowledge.runtime_registry import utcnow_iso


def _build_family(
    index_family: str,
    *,
    embedding_dim: int,
    model_name: str,
    output_kind: str = "dense",
) -> Dict[str, Any]:
    return {
        "index_family": index_family,
        "embedding_dim": embedding_dim,
        "model_name": model_name,
        "index_version": getattr(settings, "RESEARCH_INDEX_VERSION", "2026.04"),
        "builder_version": getattr(settings, "RESEARCH_INDEX_BUILDER_VERSION", "research_v2"),
        "updated_at": utcnow_iso(),
        "output_kind": output_kind,
    }


def get_index_registry_status() -> Dict[str, Any]:
    return {
        "default_family": "research_dense",
        "families": {
            "legacy_dense": _build_family(
                "legacy_dense",
                embedding_dim=384,
                model_name=settings.EMBEDDING_MODEL,
            ),
            "research_dense": _build_family(
                "research_dense",
                embedding_dim=1024,
                model_name=getattr(settings, "RESEARCH_EMBEDDING_MODEL", "BAAI/bge-m3"),
            ),
            "colbert_assets": _build_family(
                "colbert_assets",
                embedding_dim=128,
                model_name=getattr(settings, "RESEARCH_PRECISE_RETRIEVER_MODEL", "colbert-ir/colbertv2.0"),
                output_kind="late_interaction",
            ),
            "graph_assets": _build_family(
                "graph_assets",
                embedding_dim=0,
                model_name=getattr(settings, "RESEARCH_GLOBAL_ENGINE", "lightrag"),
                output_kind="graph_snapshot",
            ),
        },
    }


def resolve_index_family_for_route(route_name: str) -> Dict[str, Any]:
    registry = get_index_registry_status()["families"]
    if route_name in {"fast", "precise", "global", "multimodal"}:
        return registry["research_dense"]
    return registry["legacy_dense"]
