from __future__ import annotations

import inspect

from fastapi import APIRouter, Query

from services.knowledge.colbert.main import (
    get_colbert_registry_status,
    preload_colbert_model,
)
from services.knowledge.embedding.main import (
    get_embedding_registry_status,
    preload_research_embedding_models,
)
from services.knowledge.graphrag.assets import resolve_global_graph_context
from services.knowledge.research.adapters import build_research_runtime_profile
from services.knowledge.research.config import load_research_retrieval_config
from services.knowledge.research.index_registry import (
    get_index_registry_status,
    resolve_index_family_for_route,
)
from services.knowledge.research.runtime import (
    build_embedding_runtime_settings,
    build_rerank_runtime_settings,
)
from services.knowledge.rerank.main import (
    get_reranker_registry_status,
    preload_research_reranker_models,
)
from services.knowledge.vlm.main import (
    get_vlm_registry_status,
    preload_vlm_runtime,
)

router = APIRouter(prefix="/knowledge/research", tags=["Research Runtime"])


def build_registry_snapshot() -> dict:
    return {
        "embedding": get_embedding_registry_status(),
        "rerank": get_reranker_registry_status(),
        "precise_retriever": get_colbert_registry_status(),
        "vlm": get_vlm_registry_status(),
        "indices": get_index_registry_status(),
        "teaching_loop_capabilities": [
            "evidence_first_grading",
            "student_state_reasoning",
            "risk_ranking",
            "retrieval_constrained_exercise_generation",
            "graph_scored_learning_path",
        ],
        "grading_mode": "evidence_first",
        "graph_support": True,
        "exercise_generation_mode": "retrieval_constrained",
    }


async def preload_research_stack(
    include_heavy_reranker: bool = False,
    include_colbert: bool = True,
    include_vlm: bool = True,
) -> dict:
    embedding_result = preload_research_embedding_models(include_default=True)
    if inspect.isawaitable(embedding_result):
        embedding_result = await embedding_result

    return {
        "embedding": embedding_result,
        "rerank": preload_research_reranker_models(include_heavy=include_heavy_reranker),
        "precise_retriever": preload_colbert_model() if include_colbert else get_colbert_registry_status(),
        "vlm": preload_vlm_runtime() if include_vlm else get_vlm_registry_status(),
    }


def build_runtime_diagnostics(query: str, has_image: bool = False) -> dict:
    config = load_research_retrieval_config()
    runtime_profile = build_research_runtime_profile(query, has_image=has_image, config=config)
    embedding_runtime = build_embedding_runtime_settings(query, has_image=has_image)
    rerank_runtime = build_rerank_runtime_settings(query, has_image=has_image)
    embedding_registry = get_embedding_registry_status()
    rerank_registry = get_reranker_registry_status()
    precise_registry = get_colbert_registry_status()
    vlm_registry = get_vlm_registry_status()
    index_family = resolve_index_family_for_route(runtime_profile["route"])
    graph_context = (
        resolve_global_graph_context(query, course_id=None)
        if runtime_profile["route"] == "global"
        else {"graph_fallback": False, "packets": [], "graph_snapshot_metadata": {"available": False}}
    )
    retrieval_stack = ["hybrid_recall"]
    if runtime_profile["route"] == "global":
        retrieval_stack.insert(0, "graph_summary")
    if runtime_profile["precise_retriever_enabled"]:
        retrieval_stack.append("colbert")
    retrieval_stack.append("cross_encoder")

    return {
        "route": runtime_profile["route"],
        "embedding": embedding_runtime,
        "embedding_registry": embedding_registry,
        "rerank": rerank_runtime,
        "rerank_registry": rerank_registry,
        "precise_retriever_registry": precise_registry,
        "vlm_registry": vlm_registry,
        "precise_retriever_model": runtime_profile["precise_retriever_model"],
        "global_retrieval_engine": runtime_profile["global_retrieval_engine"],
        "final_generation_model": config.final_generation_model,
        "vlm_model": runtime_profile["vlm_model"],
        "index_family": index_family["index_family"],
        "embedding_dim": index_family["embedding_dim"],
        "retrieval_stack": retrieval_stack,
        "vision_fallback": bool(has_image and not vlm_registry.get("initialized")),
        "graph_fallback": bool(graph_context["graph_fallback"]),
        "graph_snapshot_metadata": graph_context["graph_snapshot_metadata"],
        "teaching_loop_capabilities": [
            "evidence_first_grading",
            "student_state_reasoning",
            "risk_ranking",
            "retrieval_constrained_exercise_generation",
            "graph_scored_learning_path",
        ],
        "grading_mode": "evidence_first",
        "graph_support": True,
        "exercise_generation_mode": "retrieval_constrained",
    }


@router.get("/runtime")
async def get_runtime_diagnostics(query: str = Query(...), has_image: bool = Query(False)):
    return {
        "code": 200,
        "message": "success",
        "data": build_runtime_diagnostics(query, has_image=has_image),
    }


@router.get("/registry")
async def get_registry():
    return {
        "code": 200,
        "message": "success",
        "data": build_registry_snapshot(),
    }


@router.post("/preload")
async def preload_runtime(
    include_heavy_reranker: bool = Query(False),
    include_colbert: bool = Query(True),
    include_vlm: bool = Query(True),
):
    return {
        "code": 200,
        "message": "success",
        "data": await preload_research_stack(
            include_heavy_reranker=include_heavy_reranker,
            include_colbert=include_colbert,
            include_vlm=include_vlm,
        ),
    }
