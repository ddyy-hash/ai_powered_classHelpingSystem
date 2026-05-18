from services.knowledge.embedding.research_profile import resolve_embedding_request_profile
from services.knowledge.rerank.research_profile import resolve_rerank_request_profile


def test_resolve_embedding_request_profile_prefers_research_runtime_for_global_query():
    profile = resolve_embedding_request_profile("请总结这一章的重点和整体知识结构")

    assert profile["model_name"] == "BAAI/bge-m3"
    assert profile["dimension"] == 1024
    assert profile["max_length"] == 8192


def test_resolve_embedding_request_profile_uses_multimodal_route_hint_when_image_present():
    profile = resolve_embedding_request_profile("帮我批改这张作业图片", has_image=True)

    assert profile["route"] == "multimodal"
    assert profile["device_hint"] == "cuda"


def test_resolve_rerank_request_profile_prefers_large_model_for_precise_route():
    profile = resolve_rerank_request_profile("Java 继承和组合的区别是什么？")

    assert profile["route"] == "precise"
    assert profile["model_name"] == "BAAI/bge-reranker-large"
    assert profile["batch_size"] == 12


def test_resolve_rerank_request_profile_prefers_base_model_for_fast_route():
    profile = resolve_rerank_request_profile("什么是多态")

    assert profile["route"] == "fast"
    assert profile["model_name"] == "BAAI/bge-reranker-base"
    assert profile["batch_size"] == 24
