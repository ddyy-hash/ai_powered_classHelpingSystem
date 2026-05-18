from __future__ import annotations

from services.adapt.gateway.application_showcase import build_student_activity_summary


def test_build_student_activity_summary_exposes_student_dimension_and_loop_metrics():
    summary = build_student_activity_summary(
        {
            "stu-001": {
                "student_id": "stu-001",
                "student_name": "学生001",
                "role": "student",
                "courses": {"面向对象程序设计（Java）"},
                "homework_count": 2,
                "review_count": 1,
                "exercise_count": 8,
                "submitted_exercise_count": 5,
                "correct_exercise_count": 4,
                "evaluation_count": 2,
                "avg_score": 81.5,
                "mastery_point_count": 4,
                "avg_mastery": 0.67,
                "warning_count": 1,
                "latest_activity_at": "2026-04-15T11:15:00",
            },
            "stu-002": {
                "student_id": "stu-002",
                "student_name": "学生002",
                "role": "student",
                "courses": {"计算机科学与技术专业导论"},
                "homework_count": 0,
                "review_count": 0,
                "exercise_count": 3,
                "submitted_exercise_count": 1,
                "correct_exercise_count": 0,
                "evaluation_count": 0,
                "avg_score": 0.0,
                "mastery_point_count": 2,
                "avg_mastery": 0.58,
                "warning_count": 0,
                "latest_activity_at": "2026-04-15T10:00:00",
            },
            "platform_admin_0411": {
                "student_id": "platform_admin_0411",
                "student_name": "platform_admin_0411",
                "role": "admin",
                "courses": {"面向对象程序设计（Java）"},
                "homework_count": 0,
                "review_count": 0,
                "exercise_count": 6,
                "submitted_exercise_count": 0,
                "correct_exercise_count": 0,
                "evaluation_count": 0,
                "avg_score": 0.0,
                "mastery_point_count": 0,
                "avg_mastery": 0.0,
                "warning_count": 0,
                "latest_activity_at": "2026-04-15T09:30:00",
            },
        }
    )

    assert summary["student_dimension"]["active_student_count"] == 2
    assert summary["student_dimension"]["exercise_student_count"] == 2
    assert summary["student_dimension"]["evaluated_student_count"] == 1
    assert summary["student_dimension"]["mastery_student_count"] == 2
    assert summary["student_dimension"]["warning_student_count"] == 1

    assert summary["teaching_loop"]["closed_loop_student_count"] == 1
    assert summary["teaching_loop"]["submitted_exercise_count"] == 6
    assert summary["teaching_loop"]["correct_exercise_count"] == 4
    assert summary["teaching_loop"]["evaluation_count"] == 2
    assert summary["teaching_loop"]["mastery_record_count"] == 6

    assert [item["student_id"] for item in summary["student_cases"]] == ["stu-001", "stu-002"]
    assert summary["student_cases"][0]["stage_count"] == 6
    assert summary["student_cases"][0]["ready_for_intervention"] is True
    assert summary["student_cases"][0]["courses_label"] == "面向对象程序设计（Java）"
