from services.knowledge.research.main import build_runtime_diagnostics


def test_build_runtime_diagnostics_combines_route_and_model_profiles():
    diagnostics = build_runtime_diagnostics("请总结这一章的重点和整体知识结构")

    assert diagnostics["route"] == "global"
    assert diagnostics["embedding"]["model_name"] == "BAAI/bge-m3"
    assert diagnostics["rerank"]["model_name"] == "BAAI/bge-reranker-large"
    assert diagnostics["final_generation_model"] == "kimi-k2.5"
    assert diagnostics["teaching_loop_capabilities"]
    assert diagnostics["grading_mode"] == "evidence_first"
    assert diagnostics["exercise_generation_mode"] == "retrieval_constrained"


def test_build_runtime_diagnostics_marks_multimodal_queries():
    diagnostics = build_runtime_diagnostics("帮我批改这张作业图片", has_image=True)

    assert diagnostics["route"] == "multimodal"
    assert diagnostics["vlm_model"] == "Qwen/Qwen2.5-VL-7B-Instruct-AWQ"
