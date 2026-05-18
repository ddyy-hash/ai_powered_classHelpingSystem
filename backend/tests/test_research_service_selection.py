from services.knowledge.embedding.main import resolve_research_embedding_runtime
from services.knowledge.rerank.main import resolve_research_rerank_runtime


def test_resolve_research_embedding_runtime_for_global_query_prefers_bge_m3():
    runtime = resolve_research_embedding_runtime("请总结这一章的重点和整体知识结构")

    assert runtime["model_name"] == "BAAI/bge-m3"
    assert runtime["dimension"] == 1024
    assert runtime["route"] == "global"


def test_resolve_research_embedding_runtime_for_multimodal_query_marks_image_route():
    runtime = resolve_research_embedding_runtime("帮我批改这张作业图片", has_image=True)

    assert runtime["route"] == "multimodal"
    assert runtime["device_hint"] == "cuda"


def test_resolve_research_rerank_runtime_for_precise_query_prefers_large_reranker():
    runtime = resolve_research_rerank_runtime("Java 继承和组合的区别是什么？")

    assert runtime["route"] == "precise"
    assert runtime["model_name"] == "BAAI/bge-reranker-large"


def test_resolve_research_rerank_runtime_for_fast_query_prefers_base_reranker():
    runtime = resolve_research_rerank_runtime("什么是多态")

    assert runtime["route"] == "fast"
    assert runtime["model_name"] == "BAAI/bge-reranker-base"
