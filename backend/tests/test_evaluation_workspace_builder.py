from services.intelligence.evaluate.workspace_builder import build_evaluation_workspace


def test_build_evaluation_workspace_derives_trends_courses_and_actions():
    summary = {
        "mastery": 82,
        "progress": 76,
        "grade": "A",
        "change": "+6%",
    }
    history = [
        {"date": "2026-04-01", "type": "单元测验", "score": 71, "knowledge_points": ["控制流"]},
        {"date": "2026-04-04", "type": "作业复盘", "score": 79, "knowledge_points": ["函数设计"]},
        {"date": "2026-04-07", "type": "阶段评估", "score": 86, "knowledge_points": ["循环控制"]},
    ]
    weak_points = [
        {"knowledge_point": "循环控制", "issue_count": 3, "latest_source": "最近一次作业批改"},
        {"knowledge_point": "函数设计", "issue_count": 2, "latest_source": "近期阶段评估"},
    ]
    recommendations = [
        {"knowledge_point": "循环控制", "exercise_type": "专项练习", "difficulty": "medium"},
        {"knowledge_point": "函数设计", "exercise_type": "错题巩固", "difficulty": "easy"},
    ]
    warnings = [
        {"student": "张三", "level": "high", "trigger": "循环控制"},
        {"student": "李四", "level": "medium", "trigger": "函数设计"},
    ]

    workspace = build_evaluation_workspace(
        student_id="stu-1",
        summary=summary,
        history=history,
        weak_points=weak_points,
        recommendations=recommendations,
        warnings=warnings,
    )

    assert workspace["overview"]["grade"] == "A"
    assert workspace["trend"]["direction"] == "up"
    assert workspace["trend"]["series"][-1]["score"] == 86
    assert workspace["course_cards"][0]["name"] == "循环控制"
    assert workspace["course_cards"][0]["recommended_count"] == 1
    assert "循环控制" in workspace["insights"][0]["description"]
    assert workspace["actions"][0]["label"] == "生成补救练习"
    assert workspace["teacher_panel"]["active_warning_count"] == 2


def test_build_evaluation_workspace_handles_empty_payloads():
    workspace = build_evaluation_workspace(student_id="stu-empty")

    assert workspace["overview"]["grade"] == "待评估"
    assert workspace["trend"]["series"] == []
    assert workspace["course_cards"] == []
    assert workspace["teacher_panel"]["active_warning_count"] == 0
