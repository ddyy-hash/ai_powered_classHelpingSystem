from typing import Any, Dict, Iterable, List, Optional

from services.intelligence.student_state.main import (
    KNOWLEDGE_POINT_RULES,
    build_student_state_from_reviews,
    extract_weak_points_from_reviews,
    infer_knowledge_point,
)


def build_portrait_snapshot(
    student_id: str,
    reviews: Iterable[Dict[str, Any]],
    course_name: Optional[str] = None,  # 透传课程名以启用课程专属知识点推断
) -> Dict[str, Any]:
    return build_student_state_from_reviews(student_id, reviews, course_name)


def build_learning_path(student_id: str, diagnosis_snapshot: Dict[str, Any]) -> Dict[str, Any]:
    weak_points = diagnosis_snapshot.get("weak_points", [])
    next_actions = diagnosis_snapshot.get("next_actions", [])
    recommended_actions = diagnosis_snapshot.get("recommended_actions", next_actions)

    steps = []
    if weak_points:
        for index, weak_point in enumerate(weak_points[:3]):
            steps.append(
                {
                    "step": index + 1,
                    "title": f"巩固 {weak_point['knowledge_point']}",
                    "description": (
                        f"先回看 {weak_point.get('latest_source', '近期批改问题')} 中暴露的"
                        f"“{weak_point['knowledge_point']}”问题，再完成相关补救练习。"
                    ),
                    "path_reasoning": [
                        f"最近证据来自 {weak_point.get('latest_source', '近期批改问题')}。",
                        f"当前知识缺口约为 {round(float(weak_point.get('mastery_gap', 0.3)) * 100)}%。",
                    ],
                }
            )
    for action in recommended_actions[:2]:
        steps.append(
            {
                "step": len(steps) + 1,
                "title": "执行下一步",
                "description": action,
                "path_reasoning": ["该动作来自 student state 的推荐动作汇总。"],
            }
        )

    return {
        "student_id": student_id,
        "steps": steps,
    }
