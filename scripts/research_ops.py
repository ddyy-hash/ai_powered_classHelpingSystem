#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List


ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(BACKEND_DIR / "scripts") not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR / "scripts"))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def _print_console_json(payload: Dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=True, indent=2))


def run_pytest(test_args: list[str]) -> int:
    import pytest

    args = test_args or ["backend/tests", "-q"]
    return pytest.main(args)


def run_probe(output: str | None) -> int:
    from quick_eval_helpers import build_research_probe_report

    report = build_research_probe_report(
        [
            {"query": "什么是多态", "has_image": False},
            {"query": "Java 继承和组合的区别是什么？", "has_image": False},
            {"query": "请总结这一章的重点和整体知识结构", "has_image": False},
            {"query": "帮我批改这张作业图片", "has_image": True},
        ]
    )
    _print_console_json(report)
    if output:
        Path(output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


def build_weak_label_sample(
    *,
    reviews: Iterable[Dict[str, Any]],
    sessions: Iterable[Dict[str, Any]],
) -> Dict[str, List[Dict[str, Any]]]:
    review_list = list(reviews or [])
    session_list = list(sessions or [])
    return {
        "review_goldens": [
            {
                "review_id": item.get("review_id"),
                "student_id": item.get("student_id"),
                "knowledge_tags": item.get("knowledge_tags", []),
                "evidence_chain": item.get("evidence_chain", []),
            }
            for item in review_list[:10]
        ],
        "student_state_replay": [
            {
                "student_id": item.get("student_id"),
                "session_id": item.get("session_id"),
                "messages": item.get("messages", []),
            }
            for item in session_list[:10]
        ],
        "exercise_acceptance": [
            {
                "review_id": item.get("review_id"),
                "student_id": item.get("student_id"),
                "knowledge_tags": item.get("knowledge_tags", []),
                "expected_focus": (item.get("knowledge_tags") or ["基础概念"])[0],
            }
            for item in review_list[:10]
        ],
    }


def get_phase1_command_catalog(output: Path | None = None) -> Dict[str, str]:
    output_path = str(output or Path("output") / "teaching-loop-report.json")
    return {
        "build-weak-labels": f"conda run -n learningPlatform python scripts/research_ops.py build-weak-labels --output {output_path}",
        "eval-teaching-loop": f"conda run -n learningPlatform python scripts/research_ops.py eval-teaching-loop --output {output_path}",
        "train-lite": f"conda run -n learningPlatform python scripts/research_ops.py train-lite --output {output_path}",
        "benchmark-doc-understanding": f"conda run -n learningPlatform python scripts/research_ops.py benchmark-doc-understanding --output {output_path}",
    }


def _load_sample_reviews() -> List[Dict[str, Any]]:
    from services.data.homework_review.main import HomeworkReview
    from services.data.homework_review.review_result import serialize_review_record
    from common.database.postgresql import AsyncSessionLocal
    from sqlalchemy import select

    async def _fetch() -> List[Dict[str, Any]]:
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(HomeworkReview).order_by(HomeworkReview.created_at.desc()).limit(10))
            records = result.scalars().all()
        return [serialize_review_record(record) for record in records]

    try:
        return asyncio.run(_fetch())
    except Exception:
        return [
            {
                "review_id": "sample-review-1",
                "student_id": "sample-student",
                "knowledge_tags": ["循环控制"],
                "evidence_chain": [
                    {
                        "knowledge_point": "循环控制",
                        "label": "循环控制",
                        "source": "第 12 行",
                        "reason": "循环边界错误",
                        "suggestion": "检查 for 范围",
                    }
                ],
            }
        ]


def _load_sample_sessions() -> List[Dict[str, Any]]:
    sessions_dir = BACKEND_DIR / "services" / "agent" / "crud" / "data" / "sessions"
    items: List[Dict[str, Any]] = []
    for path in sorted(sessions_dir.glob("*.json"))[:10]:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(payload, list):
            payload = {
                "session_id": path.stem,
                "messages": payload,
            }
        if not isinstance(payload, dict):
            continue
        items.append(
            {
                "session_id": payload.get("session_id") or path.stem,
                "student_id": payload.get("student_id") or payload.get("user_id") or "unknown",
                "messages": [message.get("content") for message in payload.get("messages", []) if isinstance(message, dict)],
            }
        )
    return items


def run_build_weak_labels(output: str | None) -> int:
    sample = build_weak_label_sample(reviews=_load_sample_reviews(), sessions=_load_sample_sessions())
    _print_console_json(sample)
    if output:
        Path(output).write_text(json.dumps(sample, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


def run_eval_teaching_loop(output: str | None) -> int:
    report = {
        "phase": "phase1",
        "mode": "teaching_loop_eval",
        "checks": [
            "evidence_chain_present",
            "student_state_reasoning_present",
            "exercise_blueprint_present",
            "learning_path_reasoning_present",
        ],
        "commands": get_phase1_command_catalog(Path(output) if output else None),
    }
    _print_console_json(report)
    if output:
        Path(output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


def run_train_lite(output: str | None) -> int:
    from services.intelligence.teaching_loop.lite_rankers import train_lite_rankers

    dataset = build_weak_label_sample(reviews=_load_sample_reviews(), sessions=_load_sample_sessions())
    target = Path(output) if output else None
    trained = train_lite_rankers(dataset, output_path=target)
    report = {
        "phase": "phase1",
        "mode": "train_lite",
        "status": "trained",
        "targets": [
            "student_state_ranker",
            "risk_priority_ranker",
            "exercise_blueprint_scorer",
        ],
        "artifact_path": trained["path"],
        "knowledge_priors": trained["model"].get("knowledge_priors", {}),
    }
    _print_console_json(report)
    if output:
        Path(output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


def run_benchmark_doc_understanding(output: str | None) -> int:
    report = {
        "phase": "phase1",
        "mode": "benchmark_doc_understanding",
        "online_runtime": "ollama_native/qwen2.5vl",
        "offline_candidates": ["docowl2_adapter", "paddleocr_vl_adapter"],
        "metrics": ["anchor_hit_rate", "issue_type_accuracy", "evidence_completeness"],
    }
    _print_console_json(report)
    if output:
        Path(output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


async def run_preload(include_heavy_reranker: bool) -> int:
    from services.knowledge.research.main import preload_research_stack

    result = await preload_research_stack(
        include_heavy_reranker=include_heavy_reranker,
        include_colbert=True,
        include_vlm=True,
    )
    _print_console_json(result)
    return 0


def run_graph_snapshot(course_id: str) -> int:
    from services.knowledge.graphrag.assets import build_graph_asset_snapshot

    snapshot = build_graph_asset_snapshot(
        course_id=course_id,
        chunks=[
            {"doc_id": "demo-1", "content": "本章介绍继承、封装与多态。"},
            {"doc_id": "demo-2", "content": "组合优于继承，强调低耦合设计。"},
        ],
    )
    _print_console_json(snapshot)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Research-grade platform operations")
    subparsers = parser.add_subparsers(dest="command", required=True)

    pytest_parser = subparsers.add_parser("pytest")
    pytest_parser.add_argument("pytest_args", nargs="*")

    probe_parser = subparsers.add_parser("probe")
    probe_parser.add_argument("--output")

    weak_label_parser = subparsers.add_parser("build-weak-labels")
    weak_label_parser.add_argument("--output")

    eval_loop_parser = subparsers.add_parser("eval-teaching-loop")
    eval_loop_parser.add_argument("--output")

    train_lite_parser = subparsers.add_parser("train-lite")
    train_lite_parser.add_argument("--output")

    benchmark_parser = subparsers.add_parser("benchmark-doc-understanding")
    benchmark_parser.add_argument("--output")

    preload_parser = subparsers.add_parser("preload")
    preload_parser.add_argument("--include-heavy-reranker", action="store_true")

    graph_parser = subparsers.add_parser("graph-snapshot")
    graph_parser.add_argument("--course-id", default="demo-course")

    args = parser.parse_args()

    if args.command == "pytest":
        return run_pytest(args.pytest_args)
    if args.command == "probe":
        return run_probe(args.output)
    if args.command == "build-weak-labels":
        return run_build_weak_labels(args.output)
    if args.command == "eval-teaching-loop":
        return run_eval_teaching_loop(args.output)
    if args.command == "train-lite":
        return run_train_lite(args.output)
    if args.command == "benchmark-doc-understanding":
        return run_benchmark_doc_understanding(args.output)
    if args.command == "preload":
        return asyncio.run(run_preload(args.include_heavy_reranker))
    if args.command == "graph-snapshot":
        return run_graph_snapshot(args.course_id)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
