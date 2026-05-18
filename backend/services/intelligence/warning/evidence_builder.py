from typing import Any, Dict

from services.intelligence.teaching_loop.lite_rankers import apply_risk_priority
from services.intelligence.warning.presentation import (
    normalize_warning_description,
    normalize_warning_student_name,
)


def build_warning_from_diagnosis(student_id: str, student_name: str, diagnosis_snapshot: Dict[str, Any]) -> Dict[str, Any]:
    risk = diagnosis_snapshot.get("risk", "中风险")
    weak_points = diagnosis_snapshot.get("weak_points", [])
    top = weak_points[0] if weak_points else {}
    risk_factors = apply_risk_priority(diagnosis_snapshot.get("risk_factors", []))

    if "高" in risk:
        level = "high"
    elif "低" in risk:
        level = "low"
    else:
        level = "medium"

    trigger = top.get("knowledge_point") or "近期学习表现"
    evidence = []
    if top:
        evidence.append(
            {
                "knowledge_point": top.get("knowledge_point"),
                "source": top.get("latest_source") or "近期作业问题",
                "issue_count": top.get("issue_count", 1),
                "mastery_gap": top.get("mastery_gap", 0),
            }
        )

    suggestions = top.get("suggestions") or ["建议先回看最近作业中的对应问题，再完成针对性练习。"]
    recommended_actions = diagnosis_snapshot.get("recommended_actions") or suggestions
    normalized_student = normalize_warning_student_name(student_name, student_id)

    return {
        "student_id": student_id,
        "student": normalized_student,
        "level": level,
        "description": normalize_warning_description(normalized_student, trigger, None),
        "trigger": trigger,
        "evidence": evidence,
        "suggestions": suggestions,
        "risk_factors": risk_factors,
        "recommended_actions": recommended_actions,
    }
