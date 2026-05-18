from services.data.homework_review.review_result import (
    normalize_review_result,
    serialize_review_record,
)


def test_normalize_doc_review_result():
    raw = {
        "review_id": "r-doc",
        "score": 86,
        "total_score": 100,
        "summary": "整体不错，但边界条件处理不完整。",
        "issues": [
            {
                "type": "logic",
                "message": "条件判断错误",
                "suggestion": "补充 if 分支的边界判断",
                "line": 12,
            }
        ],
        "graded_file_url": "local://graded/review.docx",
        "graded_filename": "review.docx",
    }

    result = normalize_review_result(raw, source_type="doc")

    assert result["artifact_type"] == "document"
    assert result["issue_count"] == 1
    assert result["preview_url"] is None
    assert result["issues"][0]["title"] == "逻辑问题"
    assert result["issues"][0]["location"] == "第 12 行"
    assert result["issues"][0]["reason"] == "条件判断错误"
    assert result["next_actions"]
    assert result["knowledge_tags"] == ["条件判断"]
    assert result["evidence_chain"]
    assert result["anchor_confidence"] > 0
    assert result["grading_confidence"] > 0
    assert result["teacher_actions"]


def test_normalize_image_review_result():
    raw = {
        "review_id": "r-image",
        "score": 72,
        "total_score": 100,
        "summary": "基础题有遗漏。",
        "issues": [
            {
                "question_number": 2,
                "reason": "单位漏写",
                "correct": False,
            }
        ],
        "graded_file_url": "local://graded/answer-sheet.png",
        "graded_filename": "answer-sheet.png",
        "review_details": {
            "graded_image": "local://graded/answer-sheet.png",
        },
    }

    result = normalize_review_result(raw, source_type="image")

    assert result["artifact_type"] == "image"
    assert result["preview_url"] == "local://graded/answer-sheet.png"
    assert result["issues"][0]["location"] == "第 2 题"
    assert result["issues"][0]["reason"] == "单位漏写"
    assert result["next_actions"]


def test_normalize_image_review_result_surfaces_joint_grading_fields():
    raw = {
        "review_id": "r-image-joint",
        "score": 72,
        "total_score": 100,
        "issues": [
            {
                "question_number": 2,
                "reason": "单位漏写",
                "correct": False,
            }
        ],
        "graded_file_url": "local://graded/answer-sheet.png",
        "graded_filename": "answer-sheet.png",
        "review_details": {
            "graded_image": "local://graded/answer-sheet.png",
            "primary_grader": "local_vlm",
            "auxiliary_grader": "kimi",
            "kimi_assisted": True,
            "kimi_assist_mode": "low_conf_only",
            "kimi_verdict": "mixed",
            "kimi_confidence": 0.91,
            "agreement_with_local": 0.75,
            "final_decision_source": "joint_fusion",
        },
    }

    result = normalize_review_result(raw, source_type="image")

    assert result["primary_grader"] == "local_vlm"
    assert result["auxiliary_grader"] == "kimi"
    assert result["kimi_assisted"] is True
    assert result["kimi_assist_mode"] == "low_conf_only"
    assert result["kimi_verdict"] == "mixed"
    assert result["kimi_confidence"] == 0.91
    assert result["agreement_with_local"] == 0.75
    assert result["final_decision_source"] == "joint_fusion"


def test_normalize_review_result_surfaces_runtime_and_pdf_artifacts():
    raw = {
        "review_id": "r-pdf-runtime",
        "score": 88,
        "total_score": 100,
        "issues": [
            {
                "question_id": "q-2",
                "question_number": 2,
                "page": 1,
                "reason": "步骤不完整",
                "suggestion": "补充中间推导",
                "bbox": [120, 260, 220, 320],
                "question_bbox_px": [80, 210, 240, 255],
                "answer_bbox_px": [120, 260, 220, 320],
                "question_text_ocr": "2. 化简",
                "answer_text_ocr": "x=2",
                "formula_latex": "x=2",
                "decision_source": "joint_fusion",
            }
        ],
        "graded_file_url": "local://graded/review-burned.pdf",
        "graded_filename": "review-burned.pdf",
        "review_details": {
            "summary": "联合评估完成",
            "overlay_preview_url": "local://graded/review-preview.png",
            "native_annotation_download_url": "local://graded/review-native.pdf",
            "burned_overlay_download_url": "local://graded/review-burned.pdf",
            "runtime_status": {
                "actual_backend": "transformers_qwen25vl",
                "actual_device": "cuda:0",
                "actual_processor": "qwen2.5-vl-sidecar",
                "gpu_memory_used": "18.4 GiB",
                "model_variant": "Qwen/Qwen2.5-VL-7B-Instruct-AWQ",
                "kimi_assist_mode": "always",
                "vision_fallback": False,
            },
            "grading_trace": {"fusion_strategy": "joint_fusion"},
        },
    }

    result = normalize_review_result(raw, source_type="doc")

    assert result["overlay_preview_url"] == "local://graded/review-preview.png"
    assert result["native_annotation_download_url"] == "local://graded/review-native.pdf"
    assert result["burned_overlay_download_url"] == "local://graded/review-burned.pdf"
    assert result["runtime_status"]["actual_backend"] == "transformers_qwen25vl"
    assert result["actual_device"] == "cuda:0"
    assert result["question_regions"][0]["question_id"] == "q-2"
    assert result["answer_regions"][0]["answer_bbox_px"] == [120, 260, 220, 320]
    assert result["evidence_chain"][0]["decision_source"] == "joint_fusion"
    assert result["evidence_chain"][0]["question_text_ocr"] == "2. 化简"


def test_normalize_image_review_result_ignores_boolean_preview_flags():
    raw = {
        "review_id": "r-image-bool",
        "score": 72,
        "total_score": 100,
        "issues": [],
        "graded_file_url": "local://graded/answer-sheet.png",
        "graded_filename": "answer-sheet.png",
        "review_details": {
            "graded_image": True,
        },
    }

    result = normalize_review_result(raw, source_type="image")

    assert result["artifact_type"] == "image"
    assert result["preview_url"] is None


def test_serialize_review_record_reuses_normalized_shape():
    record = type(
        "ReviewRecord",
        (),
        {
            "review_id": "r-record",
            "homework_id": "hw-1",
            "student_id": "stu-1",
            "original_filename": "作业1.docx",
            "graded_filename": "作业1-批改.docx",
            "graded_file_url": "local://graded/hw-1.docx",
            "file_size": 128,
            "score": 91,
            "total_score": 100,
            "status": "completed",
            "course": "Java",
            "issue_count": 1,
            "issues_json": None,
            "code_issues": [
                {
                    "type": "style",
                    "message": "变量命名不清晰",
                    "suggestion": "使用更有语义的变量名",
                }
            ],
            "review_details": {"summary": "整体完成较好。"},
            "created_at": None,
        },
    )()

    result = serialize_review_record(record)

    assert result["review_id"] == "r-record"
    assert result["artifact_type"] == "document"
    assert result["issue_count"] == 1
    assert result["issues"][0]["suggestion"] == "使用更有语义的变量名"
    assert result["knowledge_tags"] == ["代码规范"]
    assert result["confidence"] == result["grading_confidence"]
