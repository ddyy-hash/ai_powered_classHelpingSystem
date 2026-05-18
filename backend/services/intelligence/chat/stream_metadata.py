from __future__ import annotations

from typing import Any, Dict, List, Optional

from services.knowledge.research import (
    build_embedding_runtime_settings,
    build_research_runtime_profile,
    build_rerank_runtime_settings,
    load_research_retrieval_config,
    select_research_route,
)


def build_stream_metadata_payload(query: str, knowledge_results: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    config = load_research_retrieval_config()
    route = select_research_route(query, config=config)
    runtime_profile = build_research_runtime_profile(query, config=config)
    embedding_runtime = build_embedding_runtime_settings(query)
    rerank_runtime = build_rerank_runtime_settings(query)
    sources = [
        {
            "title": item.get("source", "知识来源"),
            "summary": (item.get("content", "") or "")[:120] or "命中资料摘要将在这里显示。",
        }
        for item in (knowledge_results or [])
    ]

    if not sources:
        sources = [
            {
                "title": f"研究级检索路径：{route.name}",
                "summary": "当前回答未命中可展示的参考资料，系统将继续使用生成式回答。",
            }
        ]

    return {
        "type": "metadata",
        "research_route": route.name,
        "research_stack": {
            "embedding_model": runtime_profile["embedding_model"],
            "embedding_dimension": embedding_runtime["dimension"],
            "reranker_model": runtime_profile["reranker_model"],
            "reranker_batch_size": rerank_runtime["batch_size"],
            "precise_retriever_model": runtime_profile["precise_retriever_model"],
            "global_retrieval_engine": runtime_profile["global_retrieval_engine"],
            "use_colbert": route.use_colbert,
            "use_raptor": route.use_raptor,
            "use_graphrag": route.use_graphrag,
            "use_vlm": route.use_vlm,
        },
        "retrieval_stack": (
            ["graph_summary", "hybrid_recall", "cross_encoder"]
            if route.use_graphrag
            else (["hybrid_recall", "colbert", "cross_encoder"] if route.use_colbert else ["hybrid_recall", "cross_encoder"])
        ),
        "graph_fallback": False,
        "vision_fallback": False,
        "sources": sources,
    }
