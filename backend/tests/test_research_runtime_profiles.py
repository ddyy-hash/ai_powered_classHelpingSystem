from services.knowledge.research.runtime import (
    build_embedding_runtime_settings,
    build_rerank_runtime_settings,
)


def test_build_embedding_runtime_settings_for_fast_route_prefers_bge_m3_dimensions():
    runtime = build_embedding_runtime_settings("什么是多态")

    assert runtime["route"] == "fast"
    assert runtime["model_name"] == "BAAI/bge-m3"
    assert runtime["dimension"] == 1024
    assert runtime["batch_size"] == 16


def test_build_embedding_runtime_settings_for_global_route_keeps_long_context_strategy():
    runtime = build_embedding_runtime_settings("请总结这一章的重点和整体知识结构")

    assert runtime["route"] == "global"
    assert runtime["max_length"] == 8192
    assert runtime["use_raptor"] is True


def test_build_rerank_runtime_settings_for_precise_route_prefers_large_model():
    runtime = build_rerank_runtime_settings("Java 继承和组合的区别是什么？")

    assert runtime["route"] == "precise"
    assert runtime["model_name"] == "BAAI/bge-reranker-large"
    assert runtime["batch_size"] == 12


def test_build_rerank_runtime_settings_for_fast_route_prefers_smaller_batch_friendly_model():
    runtime = build_rerank_runtime_settings("什么是多态")

    assert runtime["route"] == "fast"
    assert runtime["model_name"] == "BAAI/bge-reranker-base"
    assert runtime["batch_size"] == 24
