"""
补救练习包构建器

基于学生的薄弱点生成针对性的补救练习包，
帮助学生巩固和提升对特定知识点的掌握。
"""

from datetime import datetime
from typing import List, Dict, Any, Optional

from services.intelligence.teaching_loop.lite_rankers import apply_risk_priority


def build_remedial_package(
    student_id: str,
    weak_points: List[Dict[str, Any]],
    exercises: List[Dict[str, Any]],
    course_name: Optional[str] = None
) -> Dict[str, Any]:
    """
    构建补救练习包

    Args:
        student_id: 学生ID
        weak_points: 薄弱点列表
        exercises: 练习列表
        course_name: 课程名称

    Returns:
        补救练习包数据
    """
    ranked_weak_points = apply_risk_priority(weak_points)
    ranked_exercises = sorted(
        exercises,
        key=lambda item: float(item.get("blueprint_score", 0)),
        reverse=True,
    )

    # 生成包标题
    topic_names = [item.get("knowledge_point", "薄弱点") for item in ranked_weak_points[:2]]
    title = "补救练习包"
    if topic_names:
        if course_name:
            title = f"{course_name} - " + "、".join(topic_names) + "补救练习包"
        else:
            title = "、".join(topic_names) + "补救练习包"

    # 生成包说明
    package_rationale = []
    if ranked_weak_points:
        for item in ranked_weak_points[:2]:
            kp = item.get('knowledge_point', '薄弱点')
            priority = item.get('priority_score', 0)
            mastery_gap = item.get('mastery_gap', 0)
            issue_count = item.get('issue_count', 0)

            if mastery_gap > 0.5:
                level_desc = "薄弱严重"
            elif mastery_gap > 0.3:
                level_desc = "掌握不足"
            else:
                level_desc = "需要巩固"

            package_rationale.append(
                f"优先围绕\"{kp}\"补救（{level_desc}，缺口{mastery_gap:.0%}，出现{issue_count}次），"
                f"优先级 {priority:.2f}。"
            )
    else:
        package_rationale = ["当前没有显著薄弱点，练习包以巩固性练习为主。"]

    # 生成推荐动作
    recommended_actions = []
    if ranked_weak_points:
        top_wp = ranked_weak_points[0]
        kp = top_wp.get('knowledge_point', '薄弱点')
        recommended_actions = [
            f"先按练习单顺序完成基础补救题，再回看最近批改证据。",
            f"完成练习后复盘\"{kp}\"的核心概念与常见误区。",
            f"建议先复习{kp}相关知识点，再开始练习。",
            "如果连续答错，建议回看相关教学视频或教材。",
        ]
    else:
        recommended_actions = [
            "当前表现良好，可以尝试更高难度练习。",
            "建议继续复习核心知识点，保持学习节奏。",
        ]

    # 生成学习建议
    learning_suggestions = []
    if ranked_weak_points:
        for wp in ranked_weak_points[:3]:
            kp = wp.get('knowledge_point', '薄弱点')
            suggestions = wp.get('suggestions', [])
            if suggestions:
                learning_suggestions.append({
                    "knowledge_point": kp,
                    "suggestion": suggestions[0]
                })

    return {
        "package_id": f"pkg_{student_id}_{int(datetime.now().timestamp())}",
        "student_id": student_id,
        "course_name": course_name,
        "title": title,
        "generated_at": datetime.now().isoformat(),
        "exercise_count": len(ranked_exercises),
        "weak_points": ranked_weak_points,
        "exercises": ranked_exercises,
        "package_focus": ranked_weak_points[:3],
        "package_rationale": package_rationale,
        "recommended_actions": recommended_actions,
        "learning_suggestions": learning_suggestions,
        "metadata": {
            "total_weak_points": len(ranked_weak_points),
            "total_exercises": len(ranked_exercises),
            "avg_priority_score": sum(wp.get('priority_score', 0) for wp in ranked_weak_points) / max(len(ranked_weak_points), 1),
            "highest_priority_weak_point": ranked_weak_points[0].get('knowledge_point') if ranked_weak_points else None,
        }
    }
