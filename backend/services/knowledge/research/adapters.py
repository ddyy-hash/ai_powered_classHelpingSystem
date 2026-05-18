from __future__ import annotations

from typing import Any, Dict

from services.knowledge.research.config import (
    ResearchRetrievalConfig,
    ResearchRouteConfig,
    load_research_retrieval_config,
)
from services.knowledge.research.routing import select_research_route


def resolve_embedding_model(route: ResearchRouteConfig, config: ResearchRetrievalConfig) -> str:
    return route.embedding_model or config.embedding_model


def resolve_reranker_model(route: ResearchRouteConfig, config: ResearchRetrievalConfig) -> str:
    return route.reranker_model or config.strong_reranker_model


def build_research_runtime_profile(
    query: str,
    *,
    has_image: bool = False,
    config: ResearchRetrievalConfig | None = None,
) -> Dict[str, Any]:
    effective_config = config or load_research_retrieval_config()
    route = select_research_route(query, has_image=has_image, config=effective_config)

    return {
        "route": route.name,
        "embedding_model": resolve_embedding_model(route, effective_config),
        "reranker_model": resolve_reranker_model(route, effective_config),
        "precise_retriever_model": effective_config.precise_retriever_model,
        "precise_retriever_enabled": route.use_colbert,
        "global_retrieval_engine": effective_config.global_retrieval_engine,
        "use_vlm": route.use_vlm,
        "vlm_model": effective_config.vlm_model if route.use_vlm else None,
        "use_raptor": route.use_raptor,
        "use_graphrag": route.use_graphrag,
    }
