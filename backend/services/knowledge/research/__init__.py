"""Research-grade retrieval building blocks."""

from services.knowledge.research.adapters import build_research_runtime_profile
from services.knowledge.research.config import (
    ResearchRetrievalConfig,
    ResearchRouteConfig,
    load_research_retrieval_config,
)
from services.knowledge.research.runtime import (
    build_embedding_runtime_settings,
    build_rerank_runtime_settings,
)
from services.knowledge.research.index_registry import (
    get_index_registry_status,
    resolve_index_family_for_route,
)
from services.knowledge.research.routing import select_research_route

__all__ = [
    "ResearchRetrievalConfig",
    "ResearchRouteConfig",
    "build_embedding_runtime_settings",
    "build_research_runtime_profile",
    "build_rerank_runtime_settings",
    "get_index_registry_status",
    "load_research_retrieval_config",
    "resolve_index_family_for_route",
    "select_research_route",
]
