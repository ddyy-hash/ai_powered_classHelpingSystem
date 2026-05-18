import asyncio

from services.knowledge.colbert.main import (
    get_colbert_registry_status,
    preload_colbert_model,
)
from services.knowledge.research import main as research_main


def test_get_colbert_registry_status_returns_default_shape():
    status = get_colbert_registry_status()

    assert "initialized" in status
    assert "model_name" in status
    assert "device" in status


def test_preload_research_stack_awaits_embedding_preload(monkeypatch):
    async def fake_embedding_preload(include_default=True, device=None):
        return {"loaded_models": ["BAAI/bge-m3"], "failed_models": {}}

    def fake_rerank_preload(include_heavy=False):
        return {"loaded_models": ["BAAI/bge-reranker-base"], "failed_models": {}}

    monkeypatch.setattr(research_main, "preload_research_embedding_models", fake_embedding_preload)
    monkeypatch.setattr(research_main, "preload_research_reranker_models", fake_rerank_preload)

    result = asyncio.run(research_main.preload_research_stack(include_heavy_reranker=False))

    assert result["embedding"]["loaded_models"] == ["BAAI/bge-m3"]
    assert result["rerank"]["loaded_models"] == ["BAAI/bge-reranker-base"]
