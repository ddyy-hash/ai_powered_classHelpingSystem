from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class ResearchRouteConfig:
    name: str
    use_bge_m3: bool = True
    use_raptor: bool = False
    use_colbert: bool = False
    use_graphrag: bool = False
    use_vlm: bool = False
    use_strong_reranker: bool = True
    embedding_model: str | None = None
    reranker_model: str | None = None


@dataclass(frozen=True)
class ResearchRetrievalConfig:
    embedding_model: str
    strong_reranker_model: str
    precise_retriever_model: str
    global_retrieval_engine: str
    vlm_model: str
    final_generation_model: str
    routes: Dict[str, ResearchRouteConfig]


def _settings_override() -> Dict[str, str]:
    defaults = {
        "embedding_model": "BAAI/bge-m3",
        "strong_reranker_model": "BAAI/bge-reranker-large",
        "precise_retriever_model": "colbert-ir/colbertv2.0",
        "global_retrieval_engine": "lightrag",
        "vlm_model": "Qwen/Qwen2.5-VL-7B-Instruct-AWQ",
        "final_generation_model": "kimi-k2.5",
    }

    try:
        from common.core.config import settings

        defaults.update(
            {
                "embedding_model": getattr(settings, "RESEARCH_EMBEDDING_MODEL", defaults["embedding_model"]),
                "strong_reranker_model": getattr(settings, "RESEARCH_STRONG_RERANKER_MODEL", defaults["strong_reranker_model"]),
                "precise_retriever_model": getattr(settings, "RESEARCH_PRECISE_RETRIEVER_MODEL", defaults["precise_retriever_model"]),
                "global_retrieval_engine": getattr(settings, "RESEARCH_GLOBAL_ENGINE", defaults["global_retrieval_engine"]),
                "vlm_model": getattr(settings, "RESEARCH_VLM_MODEL", defaults["vlm_model"]),
                "final_generation_model": getattr(settings, "RESEARCH_FINAL_GENERATION_MODEL", defaults["final_generation_model"]),
            }
        )
    except Exception:
        pass

    return defaults


def load_research_retrieval_config() -> ResearchRetrievalConfig:
    defaults = _settings_override()
    routes = {
        "fast": ResearchRouteConfig(
            name="fast",
            use_bge_m3=True,
            use_raptor=False,
            use_colbert=False,
            use_graphrag=False,
            use_vlm=False,
            use_strong_reranker=True,
            embedding_model=defaults["embedding_model"],
            reranker_model="BAAI/bge-reranker-base",
        ),
        "precise": ResearchRouteConfig(
            name="precise",
            use_bge_m3=True,
            use_raptor=True,
            use_colbert=True,
            use_graphrag=False,
            use_vlm=False,
            use_strong_reranker=True,
            embedding_model=defaults["embedding_model"],
            reranker_model=defaults["strong_reranker_model"],
        ),
        "global": ResearchRouteConfig(
            name="global",
            use_bge_m3=True,
            use_raptor=True,
            use_colbert=False,
            use_graphrag=True,
            use_vlm=False,
            use_strong_reranker=True,
            embedding_model=defaults["embedding_model"],
            reranker_model=defaults["strong_reranker_model"],
        ),
        "multimodal": ResearchRouteConfig(
            name="multimodal",
            use_bge_m3=True,
            use_raptor=False,
            use_colbert=False,
            use_graphrag=False,
            use_vlm=True,
            use_strong_reranker=True,
            embedding_model=defaults["embedding_model"],
            reranker_model="BAAI/bge-reranker-base",
        ),
    }

    return ResearchRetrievalConfig(
        embedding_model=defaults["embedding_model"],
        strong_reranker_model=defaults["strong_reranker_model"],
        precise_retriever_model=defaults["precise_retriever_model"],
        global_retrieval_engine=defaults["global_retrieval_engine"],
        vlm_model=defaults["vlm_model"],
        final_generation_model=defaults["final_generation_model"],
        routes=routes,
    )
