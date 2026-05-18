from typing import Any, Dict, List, Optional
from datetime import datetime


def build_portrait_response(
    student_id: str,
    diagnosis_snapshot: Optional[Dict[str, Any]] = None,
    detail: Optional[Dict[str, Any]] = None,
    latest_review: Optional[Dict[str, Any]] = None,
    teacher_report: Optional[Dict[str, Any]] = None,
    analytics_snapshot: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    diagnosis = diagnosis_snapshot or {}
    base = detail or {}
    analytics = analytics_snapshot or {}

    # score_trend: analytics 返回的是最新在前，前端 sparkline 期望最旧在前
    score_trend_raw: List[float] = analytics.get("score_trend", [])
    score_trend = list(reversed(score_trend_raw)) if score_trend_raw else []

    # recommended_exercises: 从 diagnosis 中提取，前端组件依赖此字段
    recommended_exercises = (
        diagnosis.get("recommended_exercises")
        or diagnosis.get("recommended_actions")
        or []
    )

    return {
        "student_id": student_id,
        "name": base.get("name") or base.get("username") or f"学生{student_id[-4:]}",
        "avatar_url": base.get("avatar_url"),
        "updated_at": (base.get("updated_at") or datetime.utcnow()).isoformat()
            if not isinstance(base.get("updated_at"), str)
            else base.get("updated_at"),
        "mastery": diagnosis.get("mastery", 0),
        "focus": diagnosis.get("focus", 0),
        "completion": diagnosis.get("completion", 0),
        "risk": diagnosis.get("risk", "未评估"),
        "risk_score": diagnosis.get("risk_score", 0),
        "mastery_state": diagnosis.get("mastery_state", "unknown"),
        "forgetting_factor": diagnosis.get("forgetting_factor", 0),
        "evidence_support": diagnosis.get("evidence_support", 0.0),
        "risk_factors": diagnosis.get("risk_factors", []),
        "knowledge_point_predictions": diagnosis.get("knowledge_point_predictions", diagnosis.get("weak_points", [])),
        "weak_points": diagnosis.get("weak_points", []),
        "next_actions": diagnosis.get("next_actions", []),
        "recommended_actions": diagnosis.get("recommended_actions", diagnosis.get("next_actions", [])),
        "recommended_exercises": recommended_exercises,
        "evidence": diagnosis.get("evidence", []),
        "score_trend": score_trend,
        "intro": {
            "zh": base.get("intro_zh", ""),
            "en": base.get("intro_en", ""),
        },
        "research_directions": base.get("research_directions", []),
        "education": base.get("education", []),
        "work_experience": base.get("work_experience", []),
        "followers": base.get("followers", 0),
        "views": base.get("views", 0),
        "latest_review": latest_review,
        "teacher_report": teacher_report,
        "analytics": analytics,
        "prediction": analytics.get("prediction", {}),
        "platform_links": analytics.get("platform_links", {}),
    }
