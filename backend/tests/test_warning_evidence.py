from services.intelligence.warning.evidence_builder import build_warning_from_diagnosis


def test_build_warning_from_diagnosis_includes_evidence():
    warning = build_warning_from_diagnosis(
        student_id="stu-1",
        student_name="张三",
        diagnosis_snapshot={
            "risk": "高风险",
            "weak_points": [
                {
                    "knowledge_point": "循环控制",
                    "latest_source": "第 12 行：循环边界错误",
                    "issue_count": 2,
                    "suggestions": ["检查 for 范围"],
                }
            ],
        },
    )

    assert warning["level"] == "high"
    assert warning["trigger"]
    assert warning["evidence"]
    assert warning["suggestions"]
