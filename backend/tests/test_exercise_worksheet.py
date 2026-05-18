from services.intelligence.exercise.worksheet_builder import build_remedial_package


def test_build_remedial_package_groups_exercises_for_student():
    package = build_remedial_package(
        student_id="stu-1",
        weak_points=[{"knowledge_point": "循环控制"}, {"knowledge_point": "条件判断"}],
        exercises=[
            {"exercise_id": "ex1", "knowledge_point": "循环控制", "question": "Q1", "blueprint_score": 0.82},
            {"exercise_id": "ex2", "knowledge_point": "条件判断", "question": "Q2", "blueprint_score": 0.61},
        ],
    )

    assert package["student_id"] == "stu-1"
    assert package["title"]
    assert package["exercise_count"] == 2
    assert package["exercises"][0]["exercise_id"] == "ex1"
    assert package["package_focus"][0]["knowledge_point"] == "循环控制"
    assert package["package_rationale"]
