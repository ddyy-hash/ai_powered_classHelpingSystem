from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any, Dict, Iterable, List


def _to_list(value: Any) -> List[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return []


def _normalize_text(value: Any) -> str:
    return str(value or "").strip()


def _difficulty_from_level(level: int) -> str:
    if level >= 4:
        return "综合"
    if level >= 3:
        return "挑战"
    if level == 2:
        return "进阶"
    return "基础"


def _build_learning_paths(focus_node: Dict[str, Any] | None, graph_steps: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    steps = _to_list(graph_steps)
    if steps:
        return [
            {
                "step": index + 1,
                "title": item.get("title") or f"学习步骤 {index + 1}",
                "description": item.get("description") or "按当前路径继续推进。",
            }
            for index, item in enumerate(steps[:6])
        ]

    if not focus_node:
        return []

    paths = []
    for name in focus_node.get("prerequisites", []):
        paths.append(
            {
                "step": len(paths) + 1,
                "title": f"巩固 {name}",
                "description": f"先完成“{name}”的概念回看与基础训练，为当前目标搭桥。",
            }
        )

    paths.append(
        {
            "step": len(paths) + 1,
            "title": f"突破 {focus_node['label']}",
            "description": f"围绕“{focus_node['label']}”完成针对性练习与错因复盘。",
        }
    )
    return paths


def build_graph_workspace(
    knowledge_points: Iterable[Dict[str, Any]],
    weak_points: Iterable[Dict[str, Any]] | None = None,
    graph_steps: Iterable[Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    point_list = [
        {
            "point_id": item.get("point_id") or item.get("id"),
            "name": item.get("name") or item.get("label") or "未命名知识点",
            "parent_id": item.get("parent_id"),
            "level": int(item.get("level") or 1),
            "course_id": item.get("course_id") or item.get("domain") or "通用课程",
            "description": item.get("description") or "",
        }
        for item in _to_list(list(knowledge_points or []))
        if item.get("point_id") or item.get("id")
    ]

    weak_point_list = _to_list(list(weak_points or []))
    weak_map = {}
    for item in weak_point_list:
        name = _normalize_text(item.get("knowledge_point") or item.get("name"))
        if name:
            weak_map[name] = item

    point_map = {item["point_id"]: item for item in point_list}
    children_map: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for item in point_list:
        parent_id = item.get("parent_id")
        if parent_id and parent_id in point_map:
            children_map[parent_id].append(item)

    domain_counter = Counter(item["course_id"] for item in point_list)
    ordered_domains = sorted(domain_counter.items(), key=lambda pair: (-pair[1], pair[0]))
    domain_names = [name for name, _ in ordered_domains] or ["通用课程"]
    domain_index = {name: index for index, name in enumerate(domain_names)}

    level_offsets: Dict[tuple[str, int], int] = defaultdict(int)
    domain_total = max(1, len(domain_names))
    column_width = 78 / domain_total
    nodes = []

    def build_prerequisites(point_id: str) -> List[str]:
        names: List[str] = []
        current = point_map.get(point_id)
        seen = set()
        while current and current.get("parent_id") and current["parent_id"] not in seen:
            seen.add(current["parent_id"])
            parent = point_map.get(current["parent_id"])
            if not parent:
                break
            names.append(parent["name"])
            current = parent
        names.reverse()
        return names

    for item in point_list:
        domain = item["course_id"]
        level = max(1, int(item["level"]))
        slot_key = (domain, level)
        slot_index = level_offsets[slot_key]
        level_offsets[slot_key] += 1

        base_x = 11 + domain_index[domain] * column_width
        x = min(92, round(base_x + 10 + (slot_index % 3) * 7.5, 2))
        y = min(88, round(14 + (level - 1) * 18 + (slot_index // 3) * 9, 2))

        weak = weak_map.get(item["name"], {})
        priority = int(weak.get("issue_count") or weak.get("priority") or 0)
        mastery = max(32, min(96, 92 - priority * 9 - max(level - 1, 0) * 4))
        prerequisites = build_prerequisites(item["point_id"])
        successors = [child["name"] for child in children_map.get(item["point_id"], [])]
        related = prerequisites[-2:] + successors[:2]

        nodes.append(
            {
                "id": item["point_id"],
                "label": item["name"],
                "description": item["description"] or f"围绕“{item['name']}”组织的知识单元。",
                "domain": domain,
                "difficulty": _difficulty_from_level(level),
                "level": level,
                "priority": priority,
                "mastery": mastery,
                "relevance": max(40, min(98, mastery + 4)),
                "prerequisites": prerequisites,
                "successors": successors,
                "related": related,
                "x": x,
                "y": y,
                "is_weak_point": bool(priority),
            }
        )

    edges = [
        {
            "id": f"edge_{item['parent_id']}_{item['point_id']}",
            "from": item["parent_id"],
            "to": item["point_id"],
            "type": "prerequisite",
        }
        for item in point_list
        if item.get("parent_id") and item["parent_id"] in point_map
    ]

    focus_node = None
    if weak_point_list:
        weak_name = _normalize_text(weak_point_list[0].get("knowledge_point") or weak_point_list[0].get("name"))
        focus_node = next((item for item in nodes if item["label"] == weak_name), None)
    if not focus_node:
        focus_node = next((item for item in nodes if not point_map[item["id"]].get("parent_id")), None)
    if not focus_node and nodes:
        focus_node = nodes[0]

    learning_paths = _build_learning_paths(focus_node, graph_steps or [])

    insights = []
    if focus_node and focus_node.get("priority"):
        insights.append(
            {
                "title": "当前聚焦知识点",
                "description": f"“{focus_node['label']}”是当前最值得优先补强的薄弱点，可沿前置链路逐步修复。",
            }
        )
    elif focus_node:
        insights.append(
            {
                "title": "建议起点",
                "description": f"当前可从“{focus_node['label']}”开始展开图谱浏览，先建立核心主干再进入专项练习。",
            }
        )

    if learning_paths:
        insights.append(
            {
                "title": "路径联动",
                "description": f"已生成 {len(learning_paths)} 个连续学习步骤，可直接串联画像诊断与练习推荐。",
            }
        )

    if ordered_domains:
        strongest_domain = ordered_domains[0]
        insights.append(
            {
                "title": "课程覆盖",
                "description": f"当前知识图谱覆盖 {len(ordered_domains)} 个课程域，其中“{strongest_domain[0]}”节点最完整。",
            }
        )

    return {
        "nodes": nodes,
        "edges": edges,
        "domains": [{"name": name, "count": count} for name, count in ordered_domains],
        "focus_node": focus_node,
        "learning_paths": learning_paths,
        "insights": insights,
        "stats": {
            "total_nodes": len(nodes),
            "total_edges": len(edges),
            "weak_point_count": len(weak_point_list),
            "path_step_count": len(learning_paths),
            "domain_count": len(ordered_domains),
        },
    }
