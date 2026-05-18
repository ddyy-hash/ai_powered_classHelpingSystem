from services.intelligence.warning.insights_builder import build_teacher_insights


def test_build_teacher_insights_prioritizes_high_risk_students():
    warnings = [
        {
            "student_id": "stu-1",
            "student": "张三",
            "level": "high",
            "trigger": "循环控制",
            "description": "近期循环类问题反复出现。",
            "suggestions": ["安排循环专项补练"],
        },
        {
            "student_id": "stu-2",
            "student": "李四",
            "level": "medium",
            "trigger": "条件判断",
            "description": "边界条件遗漏较多。",
            "suggestions": ["先回看条件判断作业"],
        },
    ]

    result = build_teacher_insights(warnings)

    assert result["priority_students"][0]["student_id"] == "stu-1"
    assert result["summary"]["high"] == 1
    assert result["actions"]
    assert result["common_knowledge_points"][0]["knowledge_point"] == "循环控制"
    assert result["class_actions"]


def test_build_teacher_insights_repairs_corrupted_student_name_and_description():
    warnings = [
        {
            "student_id": "5f39b783-71a8-4cea-8caf-bf3646f3e0a5",
            "student": "5f39b783-71a8-4cea-8caf-bf3646f3e0a5",
            "level": "low",
            "trigger": "screenshot-demo",
            "description": "?????? 5fcd08",
            "suggestions": [],
        }
    ]

    result = build_teacher_insights(warnings)

    assert result["priority_students"][0]["student"] == "学生e0a5"
    assert result["priority_students"][0]["description"] == "学生e0a5近期在“screenshot-demo”相关内容上需要重点关注。"
