from services.intelligence.exercise.personalization import (
    build_personalization_snapshot,
    merge_personalization_weak_points,
)


def test_merge_personalization_weak_points_combines_review_and_mastery_sources():
    merged = merge_personalization_weak_points(
        review_weak_points=[
            {
                "knowledge_point": "继承",
                "issue_count": 2,
                "mastery_gap": 0.62,
                "latest_source": "第2题",
            }
        ],
        mastery_predictions=[
            {
                "knowledge_point_id": "kp-java-extends",
                "knowledge_point": "继承",
                "current_mastery_percent": 42,
                "predicted_mastery_7d": 49,
                "mastery_gap": 0.58,
                "evidence_source_count": 3,
                "mastery_trend": "up",
            },
            {
                "knowledge_point_id": "kp-java-polymorphism",
                "knowledge_point": "多态",
                "current_mastery_percent": 55,
                "predicted_mastery_7d": 59,
                "mastery_gap": 0.45,
                "evidence_source_count": 2,
                "mastery_trend": "stable",
            },
        ],
        limit=5,
    )

    assert [item["knowledge_point"] for item in merged[:2]] == ["继承", "多态"]
    assert merged[0]["current_mastery_percent"] == 42
    assert merged[0]["issue_count"] == 2
    assert merged[0]["knowledge_point_id"] == "kp-java-extends"


def test_build_personalization_snapshot_uses_student_history_and_mastery():
    weak_points = merge_personalization_weak_points(
        review_weak_points=[
            {
                "knowledge_point": "继承",
                "issue_count": 2,
                "mastery_gap": 0.62,
                "latest_source": "第2题",
            }
        ],
        mastery_predictions=[
            {
                "knowledge_point_id": "kp-java-extends",
                "knowledge_point": "继承",
                "current_mastery_percent": 42,
                "predicted_mastery_7d": 49,
                "mastery_gap": 0.58,
                "evidence_source_count": 3,
                "mastery_trend": "up",
            }
        ],
        limit=5,
    )

    snapshot = build_personalization_snapshot(
        student_id="stu-1",
        course_name="面向对象程序设计（Java）",
        weak_points=weak_points,
        mastery_predictions=[
            {
                "knowledge_point_id": "kp-java-extends",
                "knowledge_point": "继承",
                "current_mastery_percent": 42,
                "predicted_mastery_7d": 49,
                "mastery_gap": 0.58,
                "evidence_source_count": 3,
                "mastery_trend": "up",
            }
        ],
        history_summary={
            "generated_total": 12,
            "submitted_total": 8,
            "correct_total": 4,
            "latest_generated_at": "2026-04-16T01:00:00Z",
        },
        requested_difficulty="medium",
    )

    assert snapshot["student_data_connected"] is True
    assert snapshot["adaptive_difficulty"] == "easy"
    assert snapshot["history_total"] == 12
    assert snapshot["submitted_total"] == 8
    assert snapshot["correct_total"] == 4
    assert snapshot["accuracy_rate"] == 0.5
    assert snapshot["target_mastery"][0]["knowledge_point"] == "继承"
