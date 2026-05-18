from services.intelligence.exercise.recommendations import build_recommendations_for_student


def test_build_recommendations_for_student_uses_weak_points():
    recommendations = build_recommendations_for_student(
        student_id="stu-1",
        weak_points=[
            {
                "knowledge_point": "条件判断",
                "issue_count": 2,
                "suggestions": ["补充边界判断"],
            }
        ],
    )

    assert recommendations
    assert recommendations[0]["knowledge_point"] == "条件判断"
    assert recommendations[0]["reason"]
    assert recommendations[0]["exercise_type"]
    assert recommendations[0]["question_blueprint"]["knowledge_point"] == "条件判断"
    assert recommendations[0]["question_blueprint"]["bloom_level"]
    assert recommendations[0]["recommended_actions"]
    assert recommendations[0]["blueprint_score"] > 0
