from services.knowledge.research.adapters import build_research_runtime_profile
from services.knowledge.research.config import load_research_retrieval_config


def test_build_research_runtime_profile_for_fast_route_uses_bge_m3_and_light_reranker():
    config = load_research_retrieval_config()

    profile = build_research_runtime_profile("什么是多态", config=config)

    assert profile["route"] == "fast"
    assert profile["embedding_model"] == "BAAI/bge-m3"
    assert profile["reranker_model"] == "BAAI/bge-reranker-base"
    assert profile["precise_retriever_enabled"] is False


def test_build_research_runtime_profile_for_precise_route_enables_colbert_and_strong_reranker():
    config = load_research_retrieval_config()

    profile = build_research_runtime_profile("Java 继承和组合的区别是什么？", config=config)

    assert profile["route"] == "precise"
    assert profile["precise_retriever_model"] == "colbert-ir/colbertv2.0"
    assert profile["reranker_model"] == "BAAI/bge-reranker-large"
    assert profile["precise_retriever_enabled"] is True


def test_build_research_runtime_profile_for_multimodal_route_exposes_vlm_model():
    config = load_research_retrieval_config()

    profile = build_research_runtime_profile("帮我批改这张作业图片", has_image=True, config=config)

    assert profile["route"] == "multimodal"
    assert profile["vlm_model"] == "Qwen/Qwen2.5-VL-7B-Instruct-AWQ"
    assert profile["use_vlm"] is True
