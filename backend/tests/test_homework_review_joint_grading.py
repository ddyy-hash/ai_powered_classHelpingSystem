from services.data.homework_review.main import (
    _fuse_image_grade_results,
    _normalize_correct_flag,
    _should_use_kimi_assist,
)


def test_normalize_correct_flag_supports_chinese_labels():
    assert _normalize_correct_flag("正确") is True
    assert _normalize_correct_flag("错误") is False
    assert _normalize_correct_flag(True) is True
    assert _normalize_correct_flag(False) is False


def test_fuse_image_grade_results_marks_kimi_assisted_and_merges_conflicts():
    local_result = {
        "score": 28,
        "total_score": 36,
        "summary": "local",
        "marks": [
            {"question_number": "3", "correct": True, "bbox": "105,200,115,210", "reason": "local ok"},
            {"question_number": "6", "correct": False, "bbox": "205,300,250,330", "reason": "local wrong"},
        ],
        "issues": [{"question_number": "6", "description": "local issue", "suggestion": "local fix"}],
    }
    kimi_result = {
        "score": 25,
        "total_score": 36,
        "summary": "kimi",
        "marks": [
            {"question_number": "3", "correct": "错误", "reason": "kimi says wrong"},
            {"question_number": "6", "correct": "错误", "reason": "kimi confirms wrong"},
        ],
        "issues": [{"question_number": "3", "description": "kimi issue", "suggestion": "kimi fix"}],
    }

    fused = _fuse_image_grade_results(local_result, kimi_result)

    assert fused["kimi_assisted"] is True
    assert fused["primary_grader"] == "local_vlm"
    assert fused["auxiliary_grader"] == "kimi"
    assert fused["final_decision_source"] == "joint_fusion"
    assert fused["kimi_verdict"] in {"mixed", "override"}
    assert fused["kimi_confidence"] is not None
    assert fused["marks"][0]["correct"] is False
    assert fused["marks"][0]["decision_source"] == "kimi_override"
    assert fused["issues"]


def test_should_use_kimi_assist_respects_low_conf_only_mode():
    local_result = {
        "marks": [{"question_number": "1", "correct": True, "grading_confidence": 0.62}],
        "issues": [],
        "grading_confidence": 0.62,
    }

    assert _should_use_kimi_assist(local_result, "low_conf_only") is True
    assert _should_use_kimi_assist(local_result, "off") is False
