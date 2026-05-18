from services.data.homework_review.streaming_contracts import (
    _build_grading_runtime_status,
    _build_stream_grade_events,
)


def test_build_grading_runtime_status_prefers_vlm_runtime_and_assist_flags():
    status = _build_grading_runtime_status(
        {
            "vision_fallback": False,
            "vlm_runtime": {
                "engine": "transformers_qwen25vl",
                "actual_device": "cuda:0",
                "actual_model": "Qwen/Qwen2.5-VL-7B-Instruct-AWQ",
                "processor": "qwen2.5-vl-sidecar",
                "gpu_memory_used": "19.2 GiB",
            },
        }
    )

    assert status["actual_backend"] == "transformers_qwen25vl"
    assert status["actual_device"] == "cuda:0"
    assert status["actual_processor"] == "qwen2.5-vl-sidecar"
    assert status["gpu_memory_used"] == "19.2 GiB"
    assert status["model_variant"] == "Qwen/Qwen2.5-VL-7B-Instruct-AWQ"
    assert status["kimi_assist_mode"] == "always"
    assert status["vision_fallback"] is False


def test_build_stream_grade_events_emits_required_sequence():
    payload = {
        "homework_id": "hw-1",
        "review_id": "review-1",
        "question_regions": [
            {
                "question_id": "q-1",
                "page_index": 0,
                "question_bbox_px": [50, 70, 180, 120],
                "answer_bbox_px": [80, 130, 200, 220],
                "question_text_ocr": "1. 计算",
                "answer_text_ocr": "4",
                "formula_latex": "2+2=4",
                "layout_confidence": 0.94,
                "correct": True,
                "score": 5,
                "reason": "",
                "suggestion": "",
                "grading_confidence": 0.96,
                "anchor_confidence": 0.91,
            },
            {
                "question_id": "q-2",
                "page_index": 0,
                "question_bbox_px": [60, 240, 190, 290],
                "answer_bbox_px": [88, 300, 220, 380],
                "question_text_ocr": "2. 化简",
                "answer_text_ocr": "x=2",
                "formula_latex": "x=2",
                "layout_confidence": 0.9,
                "correct": False,
                "score": 0,
                "reason": "步骤缺失",
                "suggestion": "补充推导",
                "grading_confidence": 0.82,
                "anchor_confidence": 0.87,
            },
        ],
        "overlay_preview_url": "local://graded/review-1.png",
        "runtime_status": {
            "actual_backend": "transformers_qwen25vl",
            "actual_device": "cuda:0",
        },
    }

    events = _build_stream_grade_events(payload)

    assert [event["event"] for event in events] == [
        "document_preprocessed",
        "layout_ready",
        "question_regions_ready",
        "question_scored",
        "annotation_overlay_updated",
        "question_scored",
        "annotation_overlay_updated",
        "completed",
    ]
    assert events[3]["data"]["question_id"] == "q-1"
    assert events[4]["data"]["overlay_preview_url"] == "local://graded/review-1.png"
    assert events[-1]["data"]["runtime_status"]["actual_backend"] == "transformers_qwen25vl"
