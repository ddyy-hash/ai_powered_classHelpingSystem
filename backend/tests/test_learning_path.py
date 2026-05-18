from services.intelligence.learning_diagnosis.main import build_learning_path


def test_build_learning_path_prioritizes_weak_points():
    snapshot = {
        "weak_points": [
            {"knowledge_point": "循环控制", "latest_source": "第 12 行"},
            {"knowledge_point": "条件判断", "latest_source": "第 2 段"},
        ],
        "next_actions": ["先回看最近一份作业中的错误位置，再开始新的增量练习。"],
    }

    path = build_learning_path("stu-1", snapshot)

    assert path["student_id"] == "stu-1"
    assert len(path["steps"]) >= 3
    assert path["steps"][0]["title"]
    assert "循环控制" in path["steps"][0]["description"]
