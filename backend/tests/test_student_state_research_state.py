from services.intelligence.student_state.main import build_student_state_from_reviews


def test_student_state_contains_explainable_research_fields():
    state = build_student_state_from_reviews(
        "stu-research",
        [
            {
                "review_id": "r-1",
                "score": 62,
                "created_at": "2026-04-01T10:00:00",
                "issues": [
                    {
                        "reason": "循环边界错误",
                        "suggestion": "检查 for 范围",
                        "location": "第 12 行",
                        "severity": "high",
                    },
                    {
                        "reason": "条件判断遗漏",
                        "suggestion": "补充边界条件",
                        "location": "第 18 行",
                        "severity": "medium",
                    },
                ],
            }
        ],
    )

    assert state["state_version"] == "research_v3"
    assert state["risk_factors"]
    assert state["evidence_refs"]
    assert state["mastery_states"]
    assert state["mastery_states"][0]["knowledge_point"]
    assert "mastery_gap" in state["mastery_states"][0]
    assert "current_mastery_percent" in state["mastery_states"][0]
    assert "predicted_mastery_7d" in state["mastery_states"][0]
    assert "prediction_confidence" in state["mastery_states"][0]
    assert "mastery_trend" in state["mastery_states"][0]
    assert state["knowledge_point_predictions"]
