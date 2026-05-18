from __future__ import annotations

from statistics import mean
from typing import Any


def _to_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return []


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def _safe_score(value: Any) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value or "").replace("%", "").replace("分", "").strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _risk_label(score: float) -> str:
    if score >= 0.7:
        return "high"
    if score >= 0.45:
        return "medium"
    return "low"


def _urgency_label(score: float) -> str:
    if score >= 0.72:
        return "high"
    if score >= 0.48:
        return "medium"
    return "low"


def build_portrait_analytics_snapshot(
    *,
    diagnosis_snapshot: dict[str, Any] | None = None,
    reviews: list[dict[str, Any]] | None = None,
    evaluation_history: list[dict[str, Any]] | None = None,
    warnings: list[dict[str, Any]] | None = None,
    mooc_summary: dict[str, Any] | None = None,
    teacher_report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    diagnosis = diagnosis_snapshot or {}
    review_list = _to_list(reviews)
    history_list = _to_list(evaluation_history)
    warning_list = _to_list(warnings)
    mooc = mooc_summary or {}
    weak_points = _to_list(diagnosis.get("weak_points"))
    recommended_exercises = _to_list(diagnosis.get("recommended_exercises"))
    evidence = _to_list(diagnosis.get("evidence"))

    review_scores = [_safe_score(item.get("score")) for item in review_list]
    review_scores = [item for item in review_scores if item is not None]
    evaluation_scores = [_safe_score(item.get("score")) for item in history_list]
    evaluation_scores = [item for item in evaluation_scores if item is not None]
    score_series = evaluation_scores or review_scores
    latest_score = score_series[0] if score_series else _safe_score(diagnosis.get("mastery"))
    average_score = round(mean(score_series), 1) if score_series else None
    previous_score = score_series[1] if len(score_series) > 1 else None
    score_delta = round((latest_score or 0) - (previous_score or latest_score or 0), 1) if latest_score is not None else 0.0
    trend_direction = "up" if score_delta > 0 else "down" if score_delta < 0 else "stable"

    mastery = float(diagnosis.get("mastery", latest_score or 0) or 0)
    completion = float(diagnosis.get("completion", 0) or 0)
    base_risk_score = float(diagnosis.get("risk_score", 0.5) or 0.5)
    weak_point_count = len(weak_points)
    warning_count = len(warning_list)
    mooc_average_progress = float(mooc.get("average_progress", 0) or 0)
    mooc_average_score = float(mooc.get("average_score", 0) or 0)

    predicted_mastery = _clamp(
        mastery + score_delta * 0.55 - weak_point_count * 2.4 - warning_count * 1.8 + mooc_average_progress * 0.04,
        0,
        100,
    )
    predicted_completion = _clamp(
        completion + score_delta * 0.25 + len(review_list) * 1.6 - warning_count * 3.2 + mooc_average_progress * 0.06,
        0,
        100,
    )
    predicted_risk_score = _clamp(
        base_risk_score + weak_point_count * 0.045 + warning_count * 0.07 - max(score_delta, 0) * 0.006 - mooc_average_progress * 0.0012,
        0.01,
        0.99,
    )
    confidence = _clamp(
        0.25
        + min(len(review_list), 6) * 0.07
        + min(len(history_list), 6) * 0.05
        + min(len(evidence), 6) * 0.03
        + (0.08 if mooc.get("course_count") else 0.0),
        0.1,
        0.98,
    )

    if predicted_risk_score >= 0.72:
        narrative = "未来一周存在较高学情波动风险，建议优先执行补救练习、老师复核与预警跟进。"
    elif predicted_risk_score >= 0.48:
        narrative = "未来一周整体可控，但仍有关键薄弱点需要持续跟踪，建议保持增量训练。"
    else:
        narrative = "未来一周整体学习状态趋于稳定，可在保持质量的前提下逐步提高难度。"

    return {
        "review_count": len(review_list),
        "evaluation_count": len(history_list),
        "warning_count": warning_count,
        "weak_point_count": weak_point_count,
        "recommended_exercise_count": len(recommended_exercises),
        "evidence_count": len(evidence),
        "latest_score": latest_score,
        "average_score": average_score,
        "score_delta": score_delta,
        "trend_direction": trend_direction,
        "score_trend": [round(item, 1) for item in score_series[:6]],
        "prediction": {
            "predicted_mastery_7d": round(predicted_mastery, 1),
            "predicted_completion_7d": round(predicted_completion, 1),
            "predicted_risk_score_7d": round(predicted_risk_score, 3),
            "predicted_risk_level_7d": _risk_label(predicted_risk_score),
            "confidence": round(confidence, 3),
            "intervention_urgency": _urgency_label(predicted_risk_score),
            "narrative": narrative,
        },
        "platform_links": {
            "has_homework_review": bool(review_list),
            "has_warning_history": bool(warning_list),
            "has_mooc_sync": bool(mooc.get("course_count")),
            "mooc_course_count": int(mooc.get("course_count", 0) or 0),
            "mooc_average_progress": round(mooc_average_progress, 1),
            "mooc_average_score": round(mooc_average_score, 1),
            "mooc_synced_login_id": mooc.get("synced_login_id", ""),
            "teacher_report_ready": bool(teacher_report),
            "teacher_report_pushed": bool((teacher_report or {}).get("last_push")),
            "teacher_report_last_push_at": (teacher_report or {}).get("last_push", {}).get("created_at"),
        },
    }
