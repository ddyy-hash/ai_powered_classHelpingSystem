from services.knowledge.colbert import main as colbert_main
from services.knowledge.embedding import main as embedding_main
from services.knowledge.research import main as research_main
from services.knowledge.rerank import main as rerank_main
from services.knowledge.vlm import main as vlm_main


REQUIRED_REGISTRY_KEYS = {
    "recommended_model",
    "actual_model",
    "requested_device",
    "actual_device",
    "initialized",
    "loaded_models",
    "fallback_reason",
    "last_preload_at",
    "last_error",
    "engine",
    "capabilities",
}


def test_embedding_registry_exposes_unified_runtime_contract():
    status = embedding_main.get_embedding_registry_status()

    assert REQUIRED_REGISTRY_KEYS.issubset(status.keys())
    assert isinstance(status["loaded_models"], list)
    assert "encode" in status["capabilities"]


def test_reranker_registry_exposes_unified_runtime_contract():
    status = rerank_main.get_reranker_registry_status()

    assert REQUIRED_REGISTRY_KEYS.issubset(status.keys())
    assert "rerank" in status["capabilities"]


def test_colbert_registry_exposes_unified_runtime_contract():
    status = colbert_main.get_colbert_registry_status()

    assert REQUIRED_REGISTRY_KEYS.issubset(status.keys())
    assert "late_interaction_search" in status["capabilities"]


def test_vlm_registry_exposes_unified_runtime_contract():
    status = vlm_main.get_vlm_registry_status()

    assert REQUIRED_REGISTRY_KEYS.issubset(status.keys())
    assert "layout_grounding" in status["capabilities"]


def test_research_registry_snapshot_includes_vlm_registry(monkeypatch):
    monkeypatch.setattr(research_main, "get_embedding_registry_status", lambda: {"engine": "embedding"})
    monkeypatch.setattr(research_main, "get_reranker_registry_status", lambda: {"engine": "rerank"})
    monkeypatch.setattr(research_main, "get_colbert_registry_status", lambda: {"engine": "colbert"})
    monkeypatch.setattr(research_main, "get_vlm_registry_status", lambda: {"engine": "vlm"})

    snapshot = research_main.build_registry_snapshot()

    assert snapshot["embedding"]["engine"] == "embedding"
    assert snapshot["rerank"]["engine"] == "rerank"
    assert snapshot["precise_retriever"]["engine"] == "colbert"
    assert snapshot["vlm"]["engine"] == "vlm"


def test_runtime_diagnostics_reports_actual_runtime_and_fallback_flags():
    diagnostics = research_main.build_runtime_diagnostics("帮我批改这张作业图片", has_image=True)

    assert diagnostics["route"] == "multimodal"
    assert diagnostics["index_family"] == "research_dense"
    assert diagnostics["embedding_dim"] == 1024
    assert diagnostics["retrieval_stack"]
    assert "vlm_registry" in diagnostics
    assert diagnostics["vision_fallback"] in {True, False}
    assert diagnostics["graph_fallback"] in {True, False}
