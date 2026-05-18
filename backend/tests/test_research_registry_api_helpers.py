import asyncio

from services.knowledge.research import main as research_main


def test_build_registry_snapshot_combines_embedding_and_rerank_status(monkeypatch):
    monkeypatch.setattr(
        research_main,
        "get_embedding_registry_status",
        lambda: {"active_model": "BAAI/bge-m3", "loaded_models": ["BAAI/bge-m3"], "device_map": {"BAAI/bge-m3": "cuda"}},
    )
    monkeypatch.setattr(
        research_main,
        "get_reranker_registry_status",
        lambda: {"active_model": "BAAI/bge-reranker-base", "initialized": True, "model_type": "cross_encoder"},
    )

    snapshot = research_main.build_registry_snapshot()

    assert snapshot["embedding"]["active_model"] == "BAAI/bge-m3"
    assert snapshot["rerank"]["active_model"] == "BAAI/bge-reranker-base"


def test_preload_research_stack_combines_preload_results(monkeypatch):
    monkeypatch.setattr(
        research_main,
        "preload_research_embedding_models",
        lambda include_default=True, device=None: {"loaded_models": ["BAAI/bge-m3"], "failed_models": {}},
    )
    monkeypatch.setattr(
        research_main,
        "preload_research_reranker_models",
        lambda include_heavy=False: {"loaded_models": ["BAAI/bge-reranker-base"], "failed_models": {}},
    )

    result = asyncio.run(research_main.preload_research_stack(include_heavy_reranker=False))

    assert result["embedding"]["loaded_models"] == ["BAAI/bge-m3"]
    assert result["rerank"]["loaded_models"] == ["BAAI/bge-reranker-base"]
