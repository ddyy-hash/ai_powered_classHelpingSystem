from pathlib import Path

from services.intelligence.teaching_loop.lite_rankers import (
    apply_blueprint_score,
    apply_risk_priority,
    train_lite_rankers,
)


def test_train_lite_rankers_writes_model_artifact(tmp_path: Path):
    trained = train_lite_rankers(
        {
            "review_goldens": [
                {
                    "review_id": "r1",
                    "student_id": "stu-1",
                    "knowledge_tags": ["循环控制"],
                    "evidence_chain": [{"knowledge_point": "循环控制", "source": "第 12 行"}],
                }
            ],
            "exercise_acceptance": [
                {
                    "review_id": "r1",
                    "student_id": "stu-1",
                    "knowledge_tags": ["循环控制"],
                    "expected_focus": "循环控制",
                }
            ],
        },
        output_path=tmp_path / "lite-rankers.json",
    )

    assert Path(trained["path"]).exists()
    assert trained["model"]["knowledge_priors"]["循环控制"] >= 1


def test_apply_risk_priority_sorts_higher_gap_first():
    ranked = apply_risk_priority(
        [
            {"knowledge_point": "条件判断", "mastery_gap": 0.2, "issue_count": 1, "recency_factor": 0.5},
            {"knowledge_point": "循环控制", "mastery_gap": 0.6, "issue_count": 3, "recency_factor": 0.9},
        ],
        model={"knowledge_priors": {"循环控制": 3, "条件判断": 1}, "source_priors": {}, "blueprint_preferences": {}},
    )

    assert ranked[0]["knowledge_point"] == "循环控制"
    assert ranked[0]["priority_score"] >= ranked[1]["priority_score"]


def test_apply_blueprint_score_adds_generation_mode():
    scored = apply_blueprint_score(
        {
            "knowledge_point": "循环控制",
            "bloom_level": "apply",
            "difficulty": "medium",
            "exercise_type": "choice",
            "evidence_source": "第 12 行",
        },
        model={
            "knowledge_priors": {"循环控制": 2},
            "source_priors": {"第 12 行": 1},
            "blueprint_preferences": {"循环控制": {"bloom": {"apply": 2}, "difficulty": {"medium": 2}}},
        },
    )

    assert scored["blueprint_score"] > 0.6
    assert scored["recommended_generation_mode"] == "retrieval_constrained"
