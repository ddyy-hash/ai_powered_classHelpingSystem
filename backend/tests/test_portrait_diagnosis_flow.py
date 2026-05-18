from services.data.portrait.profile_builder import build_portrait_response


def test_build_portrait_response_uses_review_driven_weak_points():
    payload = build_portrait_response(
        student_id="stu-1",
        diagnosis_snapshot={
            "mastery": 64,
            "focus": 58,
            "completion": 72,
            "risk": "中风险",
            "weak_points": [
                {
                    "knowledge_point": "循环控制",
                    "issue_count": 2,
                    "latest_source": "第 12 行",
                    "suggestions": ["检查循环边界"],
                }
            ],
            "next_actions": ["先补循环边界练习"],
            "evidence": [{"label": "循环控制", "source": "第 12 行", "issue_count": 2}],
        },
    )

    assert payload["mastery"] == 64
    assert payload["focus"] == 58
    assert payload["risk"] == "中风险"
    assert payload["weak_points"][0]["knowledge_point"] == "循环控制"
    assert payload["next_actions"][0] == "先补循环边界练习"
