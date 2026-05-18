from services.data.portrait.analytics import build_portrait_analytics_snapshot


def test_build_portrait_analytics_snapshot_combines_diagnosis_reviews_and_platforms():
    payload = build_portrait_analytics_snapshot(
        diagnosis_snapshot={
            "mastery": 78,
            "completion": 72,
            "risk_score": 0.44,
            "weak_points": [
                {"knowledge_point": "多线程同步"},
                {"knowledge_point": "泛型通配符"},
            ],
            "recommended_exercises": [{"exercise_id": "ex-1"}],
            "evidence": [{"label": "多线程同步"}],
        },
        reviews=[
            {"score": 82},
            {"score": 76},
        ],
        evaluation_history=[
            {"score": "84 分"},
            {"score": "79 分"},
        ],
        warnings=[
            {"warning_id": "warn-1"},
        ],
        mooc_summary={
            "course_count": 3,
            "average_progress": 68,
            "average_score": 87,
            "synced_login_id": "teacher@example.com",
        },
        teacher_report={
            "last_push": {"created_at": "2026-04-14T10:20:30Z"},
        },
    )

    assert payload["review_count"] == 2
    assert payload["evaluation_count"] == 2
    assert payload["warning_count"] == 1
    assert payload["weak_point_count"] == 2
    assert payload["latest_score"] == 84
    assert payload["score_delta"] == 5
    assert payload["prediction"]["predicted_mastery_7d"] > 0
    assert payload["prediction"]["predicted_risk_level_7d"] in {"low", "medium", "high"}
    assert payload["platform_links"]["has_mooc_sync"] is True
    assert payload["platform_links"]["teacher_report_pushed"] is True
