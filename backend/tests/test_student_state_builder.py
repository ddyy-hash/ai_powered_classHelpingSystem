from services.intelligence.student_state.main import build_student_state_from_reviews


def test_build_student_state_from_reviews_groups_sources_by_knowledge_point():
    state = build_student_state_from_reviews(
        "stu-1",
        [
            {
                "review_id": "r1",
                "score": 72,
                "issues": [
                    {
                        "reason": "循环边界错误",
                        "suggestion": "检查 for 范围",
                        "location": "第 12 行",
                    },
                    {
                        "reason": "循环终止条件错误",
                        "suggestion": "检查 while 条件",
                        "location": "第 18 行",
                    },
                ],
            }
        ],
    )

    assert state["weak_points"][0]["knowledge_point"] == "循环控制"
    assert state["weak_points"][0]["issue_count"] == 2
    assert len(state["weak_points"][0]["sources"]) == 2


def test_build_student_state_from_reviews_includes_numeric_risk_signal():
    state = build_student_state_from_reviews(
        "stu-2",
        [
            {
                "review_id": "r2",
                "score": 55,
                "issues": [
                    {"reason": "条件判断遗漏", "suggestion": "补充边界判断", "location": "第 2 段"},
                    {"reason": "变量命名不清晰", "suggestion": "提高可读性", "location": "第 6 行"},
                    {"reason": "循环边界错误", "suggestion": "检查循环范围", "location": "第 12 行"},
                ],
            }
        ],
    )

    assert state["risk"] == "高风险"
    assert state["risk_score"] >= 0.7
    assert state["evidence"]
    assert state["mastery_state"] in {"fragile", "recovering", "stable"}
    assert state["forgetting_factor"] > 0
    assert state["evidence_support"]
    assert state["recommended_actions"]
