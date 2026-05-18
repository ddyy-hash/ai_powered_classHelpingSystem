from __future__ import annotations

from typing import Any


def _normalize_weak_points(portrait_payload: dict[str, Any]) -> list[str]:
    weak_points = portrait_payload.get("weak_points") or []
    normalized: list[str] = []
    for item in weak_points:
        if isinstance(item, dict):
            value = item.get("knowledge_point") or item.get("name")
        else:
            value = item
        if value:
            normalized.append(str(value))
    return normalized


def build_teacher_report_snapshot(
    *,
    student_id: str,
    student_name: str,
    portrait_payload: dict[str, Any],
    latest_review: dict[str, Any] | None,
) -> dict[str, Any] | None:
    if not latest_review:
        return None

    weak_points = _normalize_weak_points(portrait_payload)
    recommended_exercises = portrait_payload.get("recommended_exercises") or []
    teacher_actions = latest_review.get("teacher_actions") or portrait_payload.get("next_actions") or []

    score = latest_review.get("score")
    total_score = latest_review.get("total_score") or 100
    score_text = f"{score if score is not None else '--'}/{total_score}"

    return {
        "student_id": student_id,
        "student_name": student_name,
        "review_id": latest_review.get("review_id", ""),
        "title": f"{student_name}学情反馈",
        "score": score,
        "total_score": total_score,
        "score_text": score_text,
        "risk": portrait_payload.get("risk") or "中风险",
        "summary": latest_review.get("summary") or "系统已完成本次批改，请老师先在平台学情界面复核。",
        "weak_points": weak_points,
        "knowledge_tags": latest_review.get("knowledge_tags") or weak_points,
        "teacher_actions": teacher_actions,
        "recommended_exercise_count": len(recommended_exercises),
        "push_guidance": "老师可在平台复核后决定是否推送到钉钉群。",
        "download_url": latest_review.get("graded_file_url"),
        "preview_url": latest_review.get("preview_url") or latest_review.get("overlay_preview_url"),
    }


def build_teacher_report_context(snapshot: dict[str, Any]) -> dict[str, Any]:
    return {
        "student_name": snapshot.get("student_name", "学生"),
        "score": snapshot.get("score", "--"),
        "total_score": snapshot.get("total_score", "--"),
        "score_text": snapshot.get("score_text", "--/--"),
        "risk": snapshot.get("risk", "中风险"),
        "summary": snapshot.get("summary", ""),
        "weak_points": "、".join(snapshot.get("weak_points") or []) or "暂无明显薄弱点",
        "teacher_actions": "；".join(snapshot.get("teacher_actions") or []) or "建议老师先在平台复核后再决定是否推送。",
        "recommended_exercise_count": snapshot.get("recommended_exercise_count", 0),
        "push_guidance": snapshot.get("push_guidance", "老师可在平台复核后决定是否推送到钉钉群。"),
    }
