from services.knowledge.path_recommender import recommend_learning_path


def test_recommend_learning_path_expands_prerequisites_before_weak_point():
    knowledge_points = [
        {"point_id": "p1", "name": "Python基础", "parent_id": None, "level": 1},
        {"point_id": "p2", "name": "控制流", "parent_id": "p1", "level": 2},
        {"point_id": "p3", "name": "循环控制", "parent_id": "p2", "level": 3},
    ]

    weak_points = [
        {"knowledge_point": "循环控制", "latest_source": "第 12 行"}
    ]

    result = recommend_learning_path("stu-1", weak_points, knowledge_points)

    assert result["student_id"] == "stu-1"
    assert len(result["steps"]) >= 3
    assert result["steps"][0]["title"] == "巩固 Python基础"
    assert result["steps"][1]["title"] == "巩固 控制流"
    assert result["steps"][2]["title"] == "突破 循环控制"
