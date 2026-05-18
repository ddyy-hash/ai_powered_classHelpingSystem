from services.data.homework_review.research.contracts import build_annotation_objects
from services.data.homework_review.research.layout import choose_annotation_anchor
from services.data.homework_review.review_result import normalize_review_result


def test_choose_annotation_anchor_prefers_right_side_when_space_exists():
    anchor = choose_annotation_anchor((0.18, 0.22, 0.46, 0.38))

    assert anchor[0] >= 0.46
    assert anchor[2] > anchor[0]
    assert anchor[3] > anchor[1]


def test_choose_annotation_anchor_falls_back_below_when_right_side_is_tight():
    anchor = choose_annotation_anchor((0.83, 0.20, 0.95, 0.34))

    assert anchor[1] >= 0.34
    assert anchor[3] > anchor[1]


def test_build_annotation_objects_returns_traceable_annotation_entries():
    annotations = build_annotation_objects(
        issues=[
            {
                "question_number": 2,
                "reason": "单位漏写",
                "suggestion": "补上单位",
                "bbox": [0.24, 0.41, 0.38, 0.48],
            }
        ],
        artifact_type="image",
    )

    assert len(annotations) == 1
    assert annotations[0]["question_number"] == 2
    assert annotations[0]["evidence_bbox"] == [0.24, 0.41, 0.38, 0.48]
    assert annotations[0]["anchor_bbox"]
    assert annotations[0]["body"]


def test_build_annotation_objects_supports_pixel_bboxes_for_pdf_annotations():
    annotations = build_annotation_objects(
        issues=[
            {
                "question_number": 5,
                "reason": "步骤跳跃",
                "suggestion": "补全中间推导",
                "bbox": [120, 260, 220, 320],
                "page": 1,
            }
        ],
        artifact_type="document",
    )

    assert annotations[0]["page"] == 1
    assert annotations[0]["evidence_bbox"] == [120.0, 260.0, 220.0, 320.0]
    assert annotations[0]["anchor_bbox_px"] is not None


def test_normalize_review_result_includes_annotation_objects_for_spatial_issues():
    normalized = normalize_review_result(
        {
            "review_id": "r-spatial",
            "score": 74,
            "total_score": 100,
            "issues": [
                {
                    "question_number": 3,
                    "reason": "边界条件遗漏",
                    "suggestion": "补充分支判断",
                    "bbox": [0.52, 0.28, 0.7, 0.36],
                }
            ],
            "review_details": {},
            "graded_filename": "sheet.png",
        },
        source_type="image",
    )

    assert normalized["annotation_objects"]
    assert normalized["annotation_objects"][0]["question_number"] == 3
    assert normalized["annotation_objects"][0]["anchor_bbox"]
