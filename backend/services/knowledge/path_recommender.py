from typing import Dict, List


def _find_point_by_name(points: List[Dict], name: str):
    for point in points:
        if point.get("name") == name:
            return point
    for point in points:
        if name in (point.get("name") or ""):
            return point
    return None


def _collect_chain(point: Dict, point_map: Dict[str, Dict]) -> List[Dict]:
    chain = []
    current = point
    seen = set()
    while current and current.get("point_id") not in seen:
        chain.append(current)
        seen.add(current.get("point_id"))
        parent_id = current.get("parent_id")
        current = point_map.get(parent_id)
    chain.reverse()
    return chain


def _severity_score(value: str) -> float:
    return {
        "low": 0.15,
        "info": 0.15,
        "medium": 0.35,
        "warning": 0.35,
        "high": 0.55,
        "error": 0.55,
    }.get(str(value or "medium").lower(), 0.35)


def _build_path_score_breakdown(weak_point: Dict, *, prerequisite_distance: int, is_target: bool) -> Dict:
    mastery_gap = float(weak_point.get("mastery_gap", 0.55 if is_target else 0.3))
    recurrence_score = min(float(weak_point.get("issue_count", 1)) / 5.0, 1.0)
    recency_score = float(weak_point.get("recency_factor", 0.6))
    prerequisite_score = min(prerequisite_distance / 4.0, 1.0)
    total_score = round(
        mastery_gap * 0.40
        + prerequisite_score * 0.25
        + recurrence_score * 0.20
        + recency_score * 0.15
        + _severity_score(weak_point.get("severity")) * 0.05,
        4,
    )
    return {
        "mastery_gap": round(mastery_gap, 4),
        "prerequisite_distance": prerequisite_distance,
        "recurrence": round(recurrence_score, 4),
        "recency": round(recency_score, 4),
        "path_score": total_score,
    }


def _build_path_reasoning(point_name: str, weak_point: Dict, *, prerequisite_distance: int, is_target: bool) -> List[str]:
    evidence_source = weak_point.get("latest_source", "近期批改问题")
    reasons = [
        f"最近证据来自 {evidence_source}，说明“{weak_point.get('knowledge_point', point_name)}”仍需优先修复。",
        f"当前 mastery gap 为 {round(float(weak_point.get('mastery_gap', 0.3)), 3)}，建议优先补足知识缺口。",
    ]
    if prerequisite_distance > 0 and not is_target:
        reasons.append(f"“{point_name}”距离目标知识点还有 {prerequisite_distance} 层先修关系，先补基础可降低后续复发。")
    if is_target:
        reasons.append("该节点就是当前最直接的薄弱点，适合作为本轮补救主目标。")
    return reasons


def recommend_learning_path(student_id: str, weak_points: List[Dict], knowledge_points: List[Dict]) -> Dict:
    point_map = {point.get("point_id"): point for point in knowledge_points if point.get("point_id")}
    steps = []
    seen_titles = set()

    for weak_point in weak_points[:3]:
        name = weak_point.get("knowledge_point")
        target = _find_point_by_name(knowledge_points, name)

        if not target:
            title = f"突破 {name}"
            if title not in seen_titles:
                steps.append(
                    {
                        "step": len(steps) + 1,
                        "title": title,
                        "description": f"先回看 {weak_point.get('latest_source', '近期批改问题')}，再完成针对性练习。",
                        "recommended_order_reason": "目标知识点未在图谱中命中，先直接围绕最近证据做修复。",
                        "path_reasoning": _build_path_reasoning(
                            name,
                            weak_point,
                            prerequisite_distance=0,
                            is_target=True,
                        ),
                        "path_score_breakdown": _build_path_score_breakdown(
                            weak_point,
                            prerequisite_distance=0,
                            is_target=True,
                        ),
                    }
                )
                seen_titles.add(title)
            continue

        chain = _collect_chain(target, point_map)
        for index, point in enumerate(chain):
            is_target = point.get("name") == name
            title = f"{'突破' if is_target else '巩固'} {point.get('name')}"
            if title in seen_titles:
                continue

            prerequisite_distance = max(len(chain) - index - 1, 0)
            steps.append(
                {
                    "step": len(steps) + 1,
                    "title": title,
                    "description": (
                        f"基于知识层级先学习 {point.get('name')}，为解决 {name} 的问题建立前置基础。"
                        if not is_target
                        else f"围绕 {weak_point.get('latest_source', '近期批改问题')} 集中修复 {name}。"
                    ),
                    "recommended_order_reason": (
                        f"{point.get('name')} 是 {name} 的前置节点，先修后做可降低后续复发。"
                        if not is_target
                        else f"{name} 是当前最强弱项，优先围绕最新证据完成修复。"
                    ),
                    "path_reasoning": _build_path_reasoning(
                        point.get("name"),
                        weak_point,
                        prerequisite_distance=prerequisite_distance,
                        is_target=is_target,
                    ),
                    "path_score_breakdown": _build_path_score_breakdown(
                        weak_point,
                        prerequisite_distance=prerequisite_distance,
                        is_target=is_target,
                    ),
                }
            )
            seen_titles.add(title)

    if not steps:
        steps.append(
            {
                "step": 1,
                "title": "继续进阶学习",
                "description": "当前没有明显弱点，可以转向更高阶的综合练习和知识拓展。",
                "recommended_order_reason": "当前未检测到显著弱项，维持进阶学习顺序即可。",
                "path_reasoning": ["当前没有显著弱项，可把时间投入到综合应用与进阶拓展。"],
                "path_score_breakdown": {
                    "mastery_gap": 0.0,
                    "prerequisite_distance": 0,
                    "recurrence": 0.0,
                    "recency": 0.0,
                    "path_score": 0.0,
                },
            }
        )

    return {
        "student_id": student_id,
        "steps": steps,
    }
