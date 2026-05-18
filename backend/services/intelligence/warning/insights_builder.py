from collections import Counter
from typing import Dict, List

from services.intelligence.warning.presentation import normalize_warning_payload


LEVEL_WEIGHT = {
    "high": 3,
    "medium": 2,
    "low": 1,
}


def build_teacher_insights(warnings: List[Dict]) -> Dict:
    normalized = [normalize_warning_payload(item) for item in warnings or []]
    ordered = sorted(
        normalized,
        key=lambda item: LEVEL_WEIGHT.get(item.get("level", "low"), 0),
        reverse=True,
    )

    summary = {
        "high": sum(1 for item in ordered if item.get("level") == "high"),
        "medium": sum(1 for item in ordered if item.get("level") == "medium"),
        "low": sum(1 for item in ordered if item.get("level") == "low"),
        "total": len(ordered),
    }

    priority_students = [
        {
            "student_id": item.get("student_id"),
            "student": item.get("student"),
            "level": item.get("level"),
            "trigger": item.get("trigger"),
            "description": item.get("description"),
        }
        for item in ordered[:3]
    ]

    actions = []
    for item in ordered[:3]:
        suggestion = (item.get("suggestions") if isinstance(item.get("suggestions"), list) else []) or []
        actions.append(
            suggestion[0]
            if suggestion
            else f"优先跟进{item.get('student', '该学生')}的“{item.get('trigger', '学习风险')}”问题。"
        )

    if not actions:
        actions = ["当前没有活跃高风险学生，可优先补充知识资产并检查批改闭环。"]

    knowledge_counter: Counter[str] = Counter()
    for item in ordered:
        for factor in item.get("risk_factors", []) or []:
            knowledge_point = factor.get("knowledge_point")
            if knowledge_point:
                knowledge_counter[str(knowledge_point)] += 1
        for evidence in item.get("evidence", []) or []:
            knowledge_point = evidence.get("knowledge_point") or evidence.get("label")
            if knowledge_point:
                knowledge_counter[str(knowledge_point)] += 1
        if not knowledge_counter and item.get("trigger"):
            knowledge_counter[str(item.get("trigger"))] += 1

    common_knowledge_points = [
        {"knowledge_point": knowledge_point, "count": count}
        for knowledge_point, count in knowledge_counter.most_common(3)
    ]

    class_actions = []
    if common_knowledge_points:
        top = common_knowledge_points[0]["knowledge_point"]
        class_actions.append(f'优先围绕“{top}”组织一次班级共性讲评。')
        class_actions.append(f'针对“{top}”补充一组分层补救练习，并跟踪下一次作业回流。')
    else:
        class_actions.append("当前没有明显共性错误，可优先检查预警规则与知识资产覆盖。")

    return {
        "summary": summary,
        "priority_students": priority_students,
        "actions": actions,
        "common_knowledge_points": common_knowledge_points,
        "class_actions": class_actions,
    }
