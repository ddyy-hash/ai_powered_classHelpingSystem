from __future__ import annotations

from statistics import mean
from typing import Any, Iterable


def _prediction_key(item: dict[str, Any]) -> str:
    value = item.get("knowledge_point") or item.get("name") or item.get("knowledge_point_id")
    return str(value or "").strip().lower()


def _derive_current_mastery_percent(item: dict[str, Any]) -> float | None:
    current = item.get("current_mastery_percent")
    if current is not None:
        return round(float(current), 1)

    mastery_estimate = item.get("mastery_estimate")
    if mastery_estimate is not None:
        return round(float(mastery_estimate) * 100, 1)

    mastery_level = item.get("mastery_level")
    if mastery_level is not None:
        return round(float(mastery_level) * 100, 1)

    mastery_gap = item.get("mastery_gap")
    if mastery_gap is not None:
        return round((1 - float(mastery_gap)) * 100, 1)

    return None


def _normalize_weak_point(item: Any, default_source: str = "学习画像") -> dict[str, Any] | None:
    if isinstance(item, dict):
        name = item.get("knowledge_point") or item.get("name") or item.get("knowledge_point_id")
        if not name:
            return None
        normalized = {**item, "knowledge_point": str(name)}
    else:
        name = str(item or "").strip()
        if not name:
            return None
        normalized = {"knowledge_point": name}

    current_mastery_percent = _derive_current_mastery_percent(normalized)
    if current_mastery_percent is not None:
        normalized["current_mastery_percent"] = current_mastery_percent
    normalized.setdefault("latest_source", default_source)
    normalized.setdefault("issue_count", 0)
    normalized.setdefault("mastery_gap", round(1 - ((current_mastery_percent or 70.0) / 100), 4))
    normalized.setdefault("prediction_confidence", 0)
    normalized.setdefault("mastery_trend", "stable")
    normalized.setdefault("evidence_source_count", 0)
    return normalized


def extract_weak_point_names(items: Iterable[Any] | None) -> list[str]:
    names: list[str] = []
    for item in items or []:
        normalized = _normalize_weak_point(item)
        if not normalized:
            continue
        name = str(normalized["knowledge_point"]).strip()
        if name and name not in names:
            names.append(name)
    return names


def merge_personalization_weak_points(
    *,
    review_weak_points: Iterable[Any] | None,
    mastery_predictions: Iterable[Any] | None,
    limit: int = 5,
) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}

    for item in mastery_predictions or []:
        normalized = _normalize_weak_point(item, default_source="IRT掌握记录")
        if not normalized:
            continue
        key = _prediction_key(normalized)
        if key:
            merged[key] = normalized

    for item in review_weak_points or []:
        normalized = _normalize_weak_point(item, default_source="最近批改")
        if not normalized:
            continue
        key = _prediction_key(normalized)
        if not key:
            continue

        existing = merged.get(key, {})
        current_mastery_percent = existing.get("current_mastery_percent", normalized.get("current_mastery_percent"))
        predicted_mastery_7d = existing.get("predicted_mastery_7d", current_mastery_percent)

        merged[key] = {
            **existing,
            **normalized,
            "knowledge_point_id": existing.get("knowledge_point_id") or normalized.get("knowledge_point_id"),
            "knowledge_point": existing.get("knowledge_point") or normalized.get("knowledge_point"),
            "current_mastery_percent": current_mastery_percent,
            "predicted_mastery_7d": predicted_mastery_7d,
            "prediction_confidence": max(
                float(existing.get("prediction_confidence", 0) or 0),
                float(normalized.get("prediction_confidence", 0) or 0),
            ),
            "mastery_trend": existing.get("mastery_trend") or normalized.get("mastery_trend") or "stable",
            "mastery_gap": max(
                float(existing.get("mastery_gap", 0) or 0),
                float(normalized.get("mastery_gap", 0) or 0),
            ),
            "evidence_source_count": max(
                int(existing.get("evidence_source_count", 0) or 0),
                int(normalized.get("evidence_source_count", 0) or 0),
            ),
            "issue_count": max(
                int(existing.get("issue_count", 0) or 0),
                int(normalized.get("issue_count", 0) or 0),
            ),
            "latest_source": normalized.get("latest_source") or existing.get("latest_source") or "学习画像",
        }

    ranked = sorted(
        merged.values(),
        key=lambda item: (
            -(float(item.get("mastery_gap", 0) or 0)),
            -(int(item.get("issue_count", 0) or 0)),
            float(item.get("current_mastery_percent", 0) or 0),
        ),
    )
    return ranked[:limit]


def _pick_adaptive_difficulty(
    *,
    avg_target_mastery: float | None,
    accuracy_rate: float | None,
    requested_difficulty: str | None,
) -> str:
    if avg_target_mastery is None:
        return requested_difficulty if requested_difficulty in {"easy", "medium", "hard"} else "medium"

    if avg_target_mastery < 55 or (accuracy_rate is not None and accuracy_rate < 0.6):
        return "easy"
    if avg_target_mastery >= 78 and (accuracy_rate is None or accuracy_rate >= 0.8):
        return "hard"
    return "medium"


def build_personalization_snapshot(
    *,
    student_id: str,
    course_name: str | None,
    weak_points: Iterable[Any] | None,
    mastery_predictions: Iterable[Any] | None,
    history_summary: dict[str, Any] | None,
    requested_difficulty: str | None = None,
) -> dict[str, Any]:
    weak_point_details = merge_personalization_weak_points(
        review_weak_points=weak_points,
        mastery_predictions=mastery_predictions,
        limit=5,
    )
    weak_point_names = extract_weak_point_names(weak_point_details)

    history = history_summary or {}
    generated_total = int(history.get("generated_total", 0) or 0)
    submitted_total = int(history.get("submitted_total", 0) or 0)
    correct_total = int(history.get("correct_total", 0) or 0)
    accuracy_rate = round(correct_total / submitted_total, 4) if submitted_total else 0.0

    target_mastery = [
        {
            "knowledge_point_id": item.get("knowledge_point_id"),
            "knowledge_point": item.get("knowledge_point"),
            "current_mastery_percent": item.get("current_mastery_percent"),
            "predicted_mastery_7d": item.get("predicted_mastery_7d"),
            "mastery_trend": item.get("mastery_trend"),
            "mastery_gap": item.get("mastery_gap"),
            "issue_count": item.get("issue_count"),
            "latest_source": item.get("latest_source"),
        }
        for item in weak_point_details
    ]
    mastery_values = [
        float(item.get("current_mastery_percent"))
        for item in target_mastery
        if item.get("current_mastery_percent") is not None
    ]
    avg_target_mastery = round(mean(mastery_values), 1) if mastery_values else None

    mastery_prediction_list = [
        _normalize_weak_point(item, default_source="IRT掌握记录")
        for item in (mastery_predictions or [])
    ]
    mastered_kps = [
        item["knowledge_point"]
        for item in mastery_prediction_list
        if item and float(item.get("current_mastery_percent", 0) or 0) >= 80
    ]

    adaptive_difficulty = _pick_adaptive_difficulty(
        avg_target_mastery=avg_target_mastery,
        accuracy_rate=accuracy_rate if submitted_total else None,
        requested_difficulty=requested_difficulty,
    )

    return {
        "student_id": student_id,
        "course_name": course_name,
        "student_data_connected": bool(target_mastery or mastery_prediction_list or generated_total or submitted_total),
        "requested_difficulty": requested_difficulty,
        "adaptive_difficulty": adaptive_difficulty,
        "history_total": generated_total,
        "submitted_total": submitted_total,
        "correct_total": correct_total,
        "accuracy_rate": accuracy_rate,
        "latest_generated_at": history.get("latest_generated_at"),
        "weak_points": weak_point_names,
        "weak_point_details": weak_point_details,
        "target_mastery": target_mastery,
        "avg_target_mastery": avg_target_mastery,
        "mastered_kps": mastered_kps[:8],
        "recommendation_basis": [
            label
            for label, enabled in (
                ("review_weak_points", bool(list(weak_points or []))),
                ("mastery_predictions", bool(list(mastery_predictions or []))),
                ("exercise_history", bool(generated_total or submitted_total)),
            )
            if enabled
        ],
    }
