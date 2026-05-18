from services.knowledge.embedding import main as embedding_main
from services.knowledge.rerank import main as rerank_main


def test_list_research_embedding_models_deduplicates_route_models():
    models = embedding_main.list_research_embedding_models()

    assert "BAAI/bge-m3" in models
    assert len(models) == len(set(models))


def test_list_research_reranker_models_can_include_heavy_model():
    models = rerank_main.list_research_reranker_models(include_heavy=True)

    assert "BAAI/bge-reranker-base" in models
    assert "BAAI/bge-reranker-large" in models


def test_preload_research_reranker_models_uses_loader_for_each_unique_model(monkeypatch):
    loaded = []

    def fake_load_model(model_name="bge-reranker-base", use_cascade=False):
        loaded.append(model_name)
        return True

    monkeypatch.setattr(rerank_main.rerank_model, "load_model", fake_load_model)

    result = rerank_main.preload_research_reranker_models(include_heavy=True)

    assert result["loaded_models"] == ["BAAI/bge-reranker-base", "BAAI/bge-reranker-large"]
    assert loaded == ["BAAI/bge-reranker-base", "BAAI/bge-reranker-large"]
