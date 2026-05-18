from collections import Counter


def build_warning_trend_summary(warnings: list[dict]) -> dict:
    level_counter = Counter(item.get("level", "low") for item in warnings or [])
    trigger_counter = Counter(item.get("trigger", "学习风险") for item in warnings or [])
    knowledge_counter = Counter(
        factor.get("knowledge_point")
        for item in warnings or []
        for factor in (item.get("risk_factors", []) or [])
        if factor.get("knowledge_point")
    )
    top_trigger = trigger_counter.most_common(1)[0][0] if trigger_counter else "学习风险"

    return {
        "high": level_counter.get("high", 0),
        "medium": level_counter.get("medium", 0),
        "low": level_counter.get("low", 0),
        "top_trigger": top_trigger,
        "top_knowledge_points": [
            {"knowledge_point": knowledge_point, "count": count}
            for knowledge_point, count in knowledge_counter.most_common(3)
        ],
        "trend_cards": [
            {"title": "高风险学生", "description": f"当前有 {level_counter.get('high', 0)} 名高风险学生需要优先干预。"},
            {"title": "中低风险分层", "description": f"中风险 {level_counter.get('medium', 0)} 名，低风险 {level_counter.get('low', 0)} 名。"},
            {"title": "主要风险因子", "description": f"当前最常见的风险触发因子是“{top_trigger}”。"},
        ]
    }
