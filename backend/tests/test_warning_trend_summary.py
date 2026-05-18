from services.intelligence.warning.trend_builder import build_warning_trend_summary


def test_build_warning_trend_summary_counts_levels_and_top_trigger():
    warnings = [
        {"level": "high", "trigger": "循环控制", "risk_factors": [{"knowledge_point": "循环控制"}]},
        {"level": "medium", "trigger": "条件判断", "risk_factors": [{"knowledge_point": "条件判断"}]},
        {"level": "high", "trigger": "循环控制", "risk_factors": [{"knowledge_point": "循环控制"}]},
    ]

    summary = build_warning_trend_summary(warnings)

    assert summary["high"] == 2
    assert summary["medium"] == 1
    assert summary["top_trigger"] == "循环控制"
    assert summary["trend_cards"]
    assert summary["top_knowledge_points"][0]["knowledge_point"] == "循环控制"
