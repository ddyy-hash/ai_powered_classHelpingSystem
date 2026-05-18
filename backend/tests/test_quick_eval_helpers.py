from scripts.quick_eval_helpers import build_research_probe_report


def test_build_research_probe_report_returns_runtime_profiles_for_queries():
    report = build_research_probe_report(
        [
            {"query": "什么是多态", "has_image": False},
            {"query": "Java 继承和组合的区别是什么？", "has_image": False},
            {"query": "帮我批改这张作业图片", "has_image": True},
        ]
    )

    assert report["total_queries"] == 3
    assert report["items"][0]["route"] == "fast"
    assert report["items"][1]["route"] == "precise"
    assert report["items"][2]["route"] == "multimodal"
    assert report["items"][2]["vlm_model"] == "Qwen/Qwen2.5-VL-7B-Instruct-AWQ"
