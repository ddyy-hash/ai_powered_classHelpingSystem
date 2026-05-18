from pathlib import Path

from scripts import research_ops


def test_build_weak_label_sample_collects_expected_artifacts():
    sample = research_ops.build_weak_label_sample(
        reviews=[
            {
                "review_id": "r1",
                "student_id": "stu-1",
                "knowledge_tags": ["循环控制"],
                "evidence_chain": [{"label": "循环控制", "source": "第 12 行"}],
            }
        ],
        sessions=[
            {"session_id": "s1", "student_id": "stu-1", "messages": ["帮我解释循环边界"]},
        ],
    )

    assert sample["review_goldens"][0]["review_id"] == "r1"
    assert sample["student_state_replay"][0]["student_id"] == "stu-1"
    assert sample["exercise_acceptance"][0]["knowledge_tags"] == ["循环控制"]


def test_get_phase1_command_catalog_exposes_expected_subcommands():
    commands = research_ops.get_phase1_command_catalog(Path("tmp/output.json"))

    assert "build-weak-labels" in commands
    assert "eval-teaching-loop" in commands
    assert "train-lite" in commands
    assert "benchmark-doc-understanding" in commands
