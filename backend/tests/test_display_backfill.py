from services.maintenance.display_backfill import (
    normalize_homework_record,
    normalize_rag_doc_metadata,
    normalize_warning_record,
)


def test_normalize_rag_doc_metadata_repairs_corrupted_filename_and_keeps_raw_value():
    metadata = normalize_rag_doc_metadata(
        {"filename": "?????-eb0d6c.txt"},
        course_id="default",
    )

    assert metadata["filename"] == "知识文档-eb0d6c.txt"
    assert metadata["raw_filename"] == "?????-eb0d6c.txt"


def test_normalize_warning_record_repairs_student_name_and_description():
    repaired = normalize_warning_record(
        student_id="5f39b783-71a8-4cea-8caf-bf3646f3e0a5",
        student_name="5f39b783-71a8-4cea-8caf-bf3646f3e0a5",
        trigger="screenshot-demo",
        description="?????? 5fcd08",
    )

    assert repaired["student_name"] == "学生e0a5"
    assert repaired["description"] == "学生e0a5近期在“screenshot-demo”相关内容上需要重点关注。"


def test_normalize_homework_record_repairs_corrupted_course_and_note():
    repaired = normalize_homework_record(
        course="Java????????",
        note="??VLM????",
    )

    assert repaired["course"] == "Java面向对象程序设计"
    assert repaired["note"] == "真实作业图片本地VLM闭环验收"
