from services.knowledge.path_recommender import recommend_learning_path


def test_learning_path_contains_score_breakdown_and_reason():
    result = recommend_learning_path(
        "stu-1",
        weak_points=[
            {
                "knowledge_point": "循环控制",
                "issue_count": 3,
                "severity": "high",
                "latest_source": "第 12 行",
                "recency_factor": 0.9,
                "mastery_gap": 0.55,
            }
        ],
        knowledge_points=[
            {"point_id": "p1", "name": "Python基础", "parent_id": None, "level": 1},
            {"point_id": "p2", "name": "控制流", "parent_id": "p1", "level": 2},
            {"point_id": "p3", "name": "循环控制", "parent_id": "p2", "level": 3},
        ],
    )

    assert result["steps"]
    assert result["steps"][0]["path_score_breakdown"]
    assert result["steps"][0]["recommended_order_reason"]
    assert result["steps"][0]["path_reasoning"]
