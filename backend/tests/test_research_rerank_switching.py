from services.knowledge.rerank.main import resolve_research_rerank_runtime


def test_resolve_research_rerank_runtime_matches_large_model_for_precise_queries():
    runtime = resolve_research_rerank_runtime("Java 继承和组合的区别是什么？")

    assert runtime["model_name"] == "BAAI/bge-reranker-large"
    assert runtime["route"] == "precise"
