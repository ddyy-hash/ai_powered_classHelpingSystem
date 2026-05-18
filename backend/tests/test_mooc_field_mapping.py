from services.adapt.gateway.mooc import (
    build_mooc_summary_from_snapshot,
    normalize_mooc_courses,
    normalize_mooc_learning_progress,
    normalize_mooc_scores,
)


def test_normalize_mooc_courses_maps_permission_payload():
    courses = normalize_mooc_courses(
        [
            {
                "courseId": 1001,
                "courseName": "高等数学",
                "termId": 2001,
                "termLearnUrl": "https://example.com/math",
            }
        ]
    )

    assert courses[0]["course_id"] == 1001
    assert courses[0]["course_name"] == "高等数学"
    assert courses[0]["launch_url"] == "https://example.com/math"


def test_normalize_mooc_learning_progress_maps_open_learning_infos():
    progress_items = normalize_mooc_learning_progress(
        {
            "learningInfo": {
                "openLearningInfos": [
                    {
                        "courseId": 1001,
                        "courseName": "高等数学",
                        "learningProcess": "76.00",
                        "termId": 2001,
                        "termLearnUrl": "https://example.com/math",
                    }
                ]
            }
        }
    )

    assert progress_items[0]["course_id"] == 1001
    assert progress_items[0]["progress"] == 76


def test_normalize_mooc_scores_maps_term_score_payload():
    score = normalize_mooc_scores(
        {
            "termId": 2001,
            "openUid": "user-1",
            "termScore": 98,
            "assignmentScore": 95,
            "examScore": 88,
        }
    )

    assert score["term_id"] == 2001
    assert score["term_score"] == 98
    assert score["assignment_score"] == 95


def test_build_mooc_summary_from_snapshot_joins_courses_progress_and_scores():
    summary = build_mooc_summary_from_snapshot(
        {
            "courses": [
                {
                    "course_id": 1001,
                    "course_name": "高等数学",
                    "term_id": 2001,
                    "launch_url": "https://example.com/math",
                },
                {
                    "course_id": 1002,
                    "course_name": "大学英语",
                    "term_id": 2002,
                    "launch_url": "https://example.com/english",
                },
            ],
            "teacher_stats": {"courseCount": 2},
            "learning_progress": [
                {"course_id": 1001, "term_id": 2001, "progress": 76},
                {"course_id": 1002, "term_id": 2002, "progress": 64},
            ],
            "scores": [
                {"term_id": 2001, "term_score": 88},
                {"term_id": 2002, "term_score": 84},
            ],
        }
    )

    assert summary["course_count"] == 2
    assert summary["average_progress"] == 70
    assert summary["average_score"] == 86
    assert summary["courses"][0]["progress"] == 76
    assert summary["courses"][0]["score"] == 88
