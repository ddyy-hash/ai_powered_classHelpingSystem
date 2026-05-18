import asyncio

from services.knowledge.embedding import main as embedding_main
from services.knowledge.rerank import main as rerank_main


def test_prepare_research_embedding_runtime_falls_back_to_cpu_when_cuda_load_fails():
    attempts = []

    async def fake_loader(model_name=None, device=None):
        attempts.append((model_name, device))
        return device == "cpu"

    original_loader = embedding_main._load_embedding_model_async
    try:
        embedding_main._load_embedding_model_async = fake_loader
        runtime = asyncio.run(
            embedding_main.prepare_research_embedding_runtime(
                "请总结这一章的重点和整体知识结构"
            )
        )
    finally:
        embedding_main._load_embedding_model_async = original_loader

    assert attempts[0][1] == "cuda"
    assert attempts[1][1] == "cpu"
    assert runtime["actual_device"] == "cpu"
    assert runtime["fallback_reason"] == "cuda_load_failed"


def test_prepare_research_rerank_runtime_falls_back_from_large_to_base_model(monkeypatch):
    attempts = []

    def fake_load(model_name="bge-reranker-base", use_cascade=False):
        attempts.append(model_name)
        return model_name == "BAAI/bge-reranker-base"

    monkeypatch.setattr(rerank_main.rerank_model, "load_model", fake_load)
    monkeypatch.setattr(rerank_main.rerank_model, "model_type", "cross_encoder", raising=False)

    runtime = rerank_main.prepare_research_rerank_runtime("Java 继承和组合的区别是什么？")

    assert attempts == ["BAAI/bge-reranker-large", "BAAI/bge-reranker-base"]
    assert runtime["actual_model"] == "BAAI/bge-reranker-base"
    assert runtime["fallback_reason"] == "heavy_model_load_failed"
