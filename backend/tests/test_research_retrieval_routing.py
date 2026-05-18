from services.knowledge.research.config import load_research_retrieval_config
from services.knowledge.research.routing import select_research_route


def test_load_research_retrieval_config_uses_research_defaults():
    config = load_research_retrieval_config()

    assert config.embedding_model == "BAAI/bge-m3"
    assert config.precise_retriever_model == "colbert-ir/colbertv2.0"
    assert config.global_retrieval_engine == "lightrag"
    assert config.final_generation_model == "kimi-k2.5"
    assert config.routes["fast"].use_colbert is False
    assert config.routes["precise"].use_colbert is True


def test_select_research_route_prefers_global_for_chapter_summary_questions():
    config = load_research_retrieval_config()

    route = select_research_route("请总结这一章的重点和整体知识结构", config=config)

    assert route.name == "global"
    assert route.use_graphrag is True
    assert route.use_raptor is True


def test_select_research_route_prefers_precise_for_comparison_questions():
    config = load_research_retrieval_config()

    route = select_research_route("Java 继承和组合的区别是什么？", config=config)

    assert route.name == "precise"
    assert route.use_colbert is True
    assert route.use_strong_reranker is True


def test_select_research_route_prefers_multimodal_when_image_context_exists():
    config = load_research_retrieval_config()

    route = select_research_route(
        "帮我批改这张作业图片",
        has_image=True,
        config=config,
    )

    assert route.name == "multimodal"
    assert route.use_vlm is True


def test_select_research_route_defaults_to_fast_for_short_local_questions():
    config = load_research_retrieval_config()

    route = select_research_route("什么是多态", config=config)

    assert route.name == "fast"
    assert route.use_colbert is False
    assert route.use_graphrag is False
