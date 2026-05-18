from services.data.homework_review.main import (
    _is_source_code_file,
    _normalize_review_score,
)


def test_is_source_code_file_detects_java_files():
    assert _is_source_code_file("SpaceControlCenter.java") is True
    assert _is_source_code_file("report.docx") is False


def test_normalize_review_score_scales_ten_point_scores_to_hundred():
    score, total = _normalize_review_score(7, 10)

    assert score == 70.0
    assert total == 100.0
