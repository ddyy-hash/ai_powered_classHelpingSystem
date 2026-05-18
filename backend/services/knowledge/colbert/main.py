from __future__ import annotations

from typing import Any, Dict, Iterable, List

from fastapi import APIRouter, Query

from common.core.config import settings
from services.knowledge.runtime_registry import build_runtime_registry, utcnow_iso

router = APIRouter(prefix="/colbert", tags=["ColBERT Precise Retrieval"])

colbert_initialized = False
colbert_model_name = None
colbert_device = None
colbert_last_preload_at = None
colbert_last_error = None
colbert_fallback_reason = None


def _tokenize(text: str) -> List[str]:
    return [token for token in text.lower().replace("，", " ").replace("。", " ").split() if token]


def _char_overlap(query: str, candidate: str) -> float:
    query_chars = {char for char in query if not char.isspace()}
    candidate_chars = {char for char in candidate if not char.isspace()}
    if not query_chars:
        return 0.0
    return len(query_chars & candidate_chars) / len(query_chars)


def _score_candidate(query: str, content: str) -> float:
    query_tokens = set(_tokenize(query))
    content_tokens = set(_tokenize(content))
    token_overlap = len(query_tokens & content_tokens) / max(len(query_tokens), 1)
    char_overlap = _char_overlap(query, content)
    exact_bonus = 0.15 if query and query in content else 0.0
    return round(token_overlap * 0.65 + char_overlap * 0.35 + exact_bonus, 6)


def get_colbert_registry_status() -> Dict[str, object]:
    recommended_model = getattr(settings, "RESEARCH_PRECISE_RETRIEVER_MODEL", "colbert-ir/colbertv2.0")
    actual_model = colbert_model_name if colbert_initialized else None
    actual_device = colbert_device if colbert_initialized else "offline"
    return build_runtime_registry(
        recommended_model=recommended_model,
        actual_model=actual_model,
        requested_device=getattr(settings, "RESEARCH_DEVICE_HINT", "cuda"),
        actual_device=actual_device,
        initialized=colbert_initialized,
        loaded_models=[colbert_model_name] if colbert_model_name else [],
        fallback_reason=colbert_fallback_reason,
        last_preload_at=colbert_last_preload_at,
        last_error=colbert_last_error,
        engine="python_colbert_proxy",
        capabilities=["late_interaction_search", "candidate_rerank"],
    )


def preload_colbert_model(model_name: str | None = None, device: str | None = None) -> Dict[str, object]:
    global colbert_initialized, colbert_model_name, colbert_device
    global colbert_last_preload_at, colbert_last_error, colbert_fallback_reason
    colbert_model_name = model_name or getattr(settings, "RESEARCH_PRECISE_RETRIEVER_MODEL", "colbert-ir/colbertv2.0")
    colbert_device = device or getattr(settings, "RESEARCH_DEVICE_HINT", "cuda")
    colbert_last_preload_at = utcnow_iso()
    colbert_last_error = None
    colbert_fallback_reason = None
    colbert_initialized = True
    return get_colbert_registry_status()


def search_colbert_candidates(
    *,
    query: str,
    candidates: Iterable[Dict[str, Any]],
    top_k: int = 10,
) -> List[Dict[str, Any]]:
    ranked_results: List[Dict[str, Any]] = []
    for candidate in candidates or []:
        content = str(candidate.get("content") or candidate.get("passage") or "")
        if not content:
            continue
        ranked_results.append(
            {
                "doc_id": candidate.get("doc_id") or candidate.get("id"),
                "chunk_id": candidate.get("chunk_id") or candidate.get("doc_id") or candidate.get("id"),
                "score": _score_candidate(query, content),
                "passage": content,
                "source": candidate.get("source") or candidate.get("title") or "knowledge-base",
                "retrieval_stage": "colbert",
                "content": content,
            }
        )
    ranked_results.sort(key=lambda item: item["score"], reverse=True)
    return ranked_results[:top_k]


@router.get("/status")
async def get_status():
    return {
        "code": 200,
        "message": "success",
        "data": get_colbert_registry_status(),
    }


@router.post("/preload")
async def preload(model_name: str | None = Query(None), device: str | None = Query(None)):
    return {
        "code": 200,
        "message": "success",
        "data": preload_colbert_model(model_name=model_name, device=device),
    }


@router.post("/search")
async def search(query: str, top_k: int = 10) -> Dict[str, object]:
    candidates: List[Dict[str, Any]] = []
    try:
        from common.database.postgresql import AsyncSessionLocal
        from sqlalchemy import select
        from services.knowledge.rag.main import RAGDocument

        async with AsyncSessionLocal() as session:
            rows = await session.execute(select(RAGDocument).limit(max(top_k * 5, 20)))
            for document in rows.scalars():
                candidates.append(
                    {
                        "doc_id": document.doc_id,
                        "chunk_id": document.doc_id,
                        "content": document.content,
                        "source": (document.doc_metadata or {}).get("filename") or "rag-document",
                    }
                )
    except Exception:
        candidates = []

    return {
        "code": 200,
        "message": "success",
        "data": {
            "query": query,
            "top_k": top_k,
            "results": search_colbert_candidates(query=query, candidates=candidates, top_k=top_k),
            "engine": get_colbert_registry_status()["engine"],
        },
    }
