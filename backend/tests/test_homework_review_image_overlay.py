from services.data.homework_review.main import _bbox_to_norm01, _mark_center_from_dict


def test_bbox_to_norm01_supports_absolute_string_values():
    mk = {"bbox": "105,200,115,210"}

    bbox = _bbox_to_norm01(mk, 1000, 2000)

    assert bbox is not None
    x0, y0, x1, y1 = bbox
    assert round(x0, 3) == 0.105
    assert round(y0, 3) == 0.1
    assert round(x1, 3) == 0.115
    assert round(y1, 3) == 0.105


def test_mark_center_uses_bbox_for_correct_answers():
    mk = {"bbox": [100, 200, 220, 280], "correct": True}

    center = _mark_center_from_dict(mk, 0, 5, 1000, 1000)

    assert center is not None
    nx, ny = center
    assert round(nx, 3) == 0.232
    assert round(ny, 3) == 0.24


def test_mark_center_skips_correct_answer_without_anchor():
    mk = {"question_number": "1", "correct": True}

    center = _mark_center_from_dict(mk, 0, 5, 1000, 1000)

    assert center is None
