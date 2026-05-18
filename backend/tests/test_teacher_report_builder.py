from services.data.portrait.teacher_report import (
    build_teacher_report_context,
    build_teacher_report_snapshot,
)


def test_build_teacher_report_snapshot_uses_latest_review_and_portrait_context():
    snapshot = build_teacher_report_snapshot(
        student_id="student-1",
        student_name="张三",
        portrait_payload={
            "risk": "高风险",
            "weak_points": [
                {"knowledge_point": "函数应用"},
                {"knowledge_point": "条件判断"},
            ],
            "recommended_exercises": [
                {"exercise_id": "ex-1"},
                {"exercise_id": "ex-2"},
            ],
            "next_actions": ["先复盘错题", "安排针对性补救练习"],
        },
        latest_review={
            "review_id": "review-1",
            "score": 82,
            "total_score": 100,
            "summary": "函数调用和条件分支有明显失分。",
            "teacher_actions": ["讲评函数调用", "补充条件分支专项训练"],
            "knowledge_tags": ["函数应用", "条件判断"],
            "issue_count": 3,
        },
    )

    assert snapshot["review_id"] == "review-1"
    assert snapshot["score_text"] == "82/100"
    assert snapshot["student_name"] == "张三"
    assert snapshot["risk"] == "高风险"
    assert snapshot["recommended_exercise_count"] == 2
    assert snapshot["teacher_actions"][0] == "讲评函数调用"
    assert "老师可在平台复核后决定是否推送到钉钉群" in snapshot["push_guidance"]


def test_build_teacher_report_context_flattens_lists_for_templates():
    context = build_teacher_report_context(
        {
            "student_name": "张三",
            "score_text": "82/100",
            "risk": "高风险",
            "summary": "函数调用和条件分支有明显失分。",
            "weak_points": ["函数应用", "条件判断"],
            "teacher_actions": ["讲评函数调用", "补充条件分支专项训练"],
            "recommended_exercise_count": 2,
            "push_guidance": "老师可在平台复核后决定是否推送到钉钉群。",
        }
    )

    assert context["student_name"] == "张三"
    assert context["weak_points"] == "函数应用、条件判断"
    assert context["teacher_actions"] == "讲评函数调用；补充条件分支专项训练"
    assert context["recommended_exercise_count"] == 2


def test_build_teacher_report_snapshot_preserves_artifact_links():
    snapshot = build_teacher_report_snapshot(
        student_id="student-1",
        student_name="张三",
        portrait_payload={
            "risk": "高风险",
            "weak_points": [],
            "recommended_exercises": [],
            "next_actions": [],
        },
        latest_review={
            "review_id": "review-1",
            "score": 82,
            "total_score": 100,
            "summary": "函数调用和条件分支有明显失分。",
            "graded_file_url": "/api/v1/homework_review/review-1/download",
            "preview_url": "/preview/review-1",
        },
    )

    assert snapshot["download_url"] == "/api/v1/homework_review/review-1/download"
    assert snapshot["preview_url"] == "/preview/review-1"
