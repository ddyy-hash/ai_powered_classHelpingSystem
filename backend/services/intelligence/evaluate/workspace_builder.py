from __future__ import annotations

from collections import Counter
from typing import Any, Dict, Iterable, List


def _to_list(value: Any) -> List[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return []


def _score_value(value: Any) -> int | None:
    if isinstance(value, (int, float)):
        return int(round(value))
    text = str(value or "").strip().replace("分", "")
    if not text:
        return None
    try:
        return int(round(float(text)))
    except ValueError:
        return None


def _grade_from_progress(progress: int) -> str:
    if progress >= 90:
        return "A+"
    if progress >= 80:
        return "A"
    if progress >= 70:
        return "B"
    if progress >= 60:
        return "C"
    return "D"


def _tone_from_progress(progress: int) -> str:
    if progress >= 80:
        return "tone-success"
    if progress >= 65:
        return "tone-warning"
    return "tone-info"


def build_evaluation_workspace(
    student_id: str,
    summary: Dict[str, Any] | None = None,
    history: Iterable[Dict[str, Any]] | None = None,
    weak_points: Iterable[Dict[str, Any]] | None = None,
    recommendations: Iterable[Dict[str, Any]] | None = None,
    warnings: Iterable[Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    summary_data = summary or {}
    history_list = sorted(_to_list(list(history or [])), key=lambda item: item.get("date") or item.get("created_at") or "")
    weak_list = sorted(
        _to_list(list(weak_points or [])),
        key=lambda item: item.get("issue_count") or item.get("priority") or 0,
        reverse=True,
    )
    recommendation_list = _to_list(list(recommendations or []))
    warning_list = _to_list(list(warnings or []))

    mastery = int(round(float(summary_data.get("mastery", 0) or 0))) if summary_data.get("mastery") is not None else 0
    progress = int(round(float(summary_data.get("progress", mastery) or mastery)))
    grade = summary_data.get("grade") or (_grade_from_progress(progress) if progress else "待评估")
    change = str(summary_data.get("change") or "0%")

    trend_series = []
    for index, item in enumerate(history_list):
        score = _score_value(item.get("score"))
        if score is None:
            continue
        trend_series.append(
            {
                "index": index + 1,
                "date": item.get("date") or item.get("created_at") or f"第 {index + 1} 次",
                "label": item.get("type") or item.get("title") or f"评估 {index + 1}",
                "score": score,
            }
        )

    if len(trend_series) >= 2:
        delta = trend_series[-1]["score"] - trend_series[0]["score"]
    else:
        try:
            delta = int(float(change.replace("%", "")))
        except ValueError:
            delta = 0

    direction = "up" if delta > 0 else "down" if delta < 0 else "stable"
    recommendation_counter = Counter(
        str(item.get("knowledge_point") or item.get("knowledge_point_id") or "").strip()
        for item in recommendation_list
        if str(item.get("knowledge_point") or item.get("knowledge_point_id") or "").strip()
    )

    course_cards = []
    for item in weak_list:
        name = str(item.get("knowledge_point") or item.get("name") or "").strip()
        if not name:
            continue
        issue_count = int(item.get("issue_count") or item.get("priority") or 1)
        progress_value = max(38, min(92, 90 - issue_count * 8))
        course_cards.append(
            {
                "name": name,
                "summary": item.get("latest_source") or "来自最近一次评估与作业诊断。",
                "progress": progress_value,
                "grade": _grade_from_progress(progress_value),
                "tone": _tone_from_progress(progress_value),
                "issue_count": issue_count,
                "recommended_count": recommendation_counter.get(name, 0),
            }
        )

    insights = []
    if weak_list:
        top = weak_list[0]
        insights.append(
            {
                "title": "优先补强项",
                "description": f"“{top.get('knowledge_point') or top.get('name')}”是当前最需要优先修复的知识点，问题来源于 {top.get('latest_source') or '近期评估记录'}。",
            }
        )
    if trend_series:
        insights.append(
            {
                "title": "阶段趋势",
                "description": f"最近 {len(trend_series)} 次评估整体呈{ '上升' if direction == 'up' else '下降' if direction == 'down' else '平稳' }趋势，最新得分 {trend_series[-1]['score']} 分。",
            }
        )
    if recommendation_list:
        insights.append(
            {
                "title": "练习联动",
                "description": f"系统已为 {len(recommendation_counter)} 个知识点匹配 {len(recommendation_list)} 条练习建议，可直接转入补救训练。",
            }
        )

    actions = []
    if weak_list:
        actions.append(
            {
                "label": "生成补救练习",
                "type": "exercise",
                "target": weak_list[0].get("knowledge_point") or weak_list[0].get("name"),
            }
        )
    actions.append({"label": "导出评估报告", "type": "export"})
    actions.append({"label": "回看最近批改", "type": "review"})

    trigger_counter = Counter(item.get("trigger") or "学习风险" for item in warning_list)

    return {
        "student_id": student_id,
        "overview": {
            "mastery": mastery,
            "progress": progress,
            "grade": grade,
            "change": change,
        },
        "trend": {
            "direction": direction,
            "delta": delta,
            "series": trend_series,
        },
        "course_cards": course_cards,
        "insights": insights,
        "actions": actions,
        "teacher_panel": {
            "active_warning_count": len(warning_list),
            "top_trigger": trigger_counter.most_common(1)[0][0] if trigger_counter else "",
        },
    }
