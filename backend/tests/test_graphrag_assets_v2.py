from services.knowledge.graphrag.assets import (
    build_graph_asset_snapshot,
    resolve_global_graph_context,
)


def test_resolve_global_graph_context_returns_packets_when_assets_exist():
    snapshot = build_graph_asset_snapshot(
        course_id="java-oop",
        chunks=[
            {"doc_id": "d1", "content": "本章介绍继承、封装和多态。"},
            {"doc_id": "d2", "content": "组合优于继承，强调低耦合设计。"},
        ],
    )

    context = resolve_global_graph_context("总结这一章的重点", course_id="java-oop", snapshot=snapshot)

    assert context["graph_fallback"] is False
    assert context["packets"]
    assert context["graph_snapshot_metadata"]["course_id"] == "java-oop"


def test_resolve_global_graph_context_marks_fallback_when_assets_missing():
    context = resolve_global_graph_context("总结这一章的重点", course_id="missing-course", snapshot=None)

    assert context["graph_fallback"] is True
    assert context["packets"] == []

