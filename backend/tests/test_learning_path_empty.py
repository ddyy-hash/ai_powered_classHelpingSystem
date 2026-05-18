from services.intelligence.learning_diagnosis.main import build_learning_path


def test_build_learning_path_returns_empty_steps_without_real_diagnosis():
    payload = build_learning_path(
        "student-1",
        {
            "weak_points": [],
            "next_actions": [],
            "recommended_actions": [],
        },
    )

    assert payload["student_id"] == "student-1"
    assert payload["steps"] == []
