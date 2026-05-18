from __future__ import annotations

import os
from typing import Any, Dict, Iterable, List


def _as_list(value: Any) -> List[dict]:
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    return []


def _build_grading_runtime_status(payload: Dict[str, Any] | None) -> Dict[str, Any]:
    payload = payload or {}
    runtime_status = payload.get("runtime_status") if isinstance(payload.get("runtime_status"), dict) else {}
    vlm_runtime = payload.get("vlm_runtime") if isinstance(payload.get("vlm_runtime"), dict) else {}

    actual_backend = (
        runtime_status.get("actual_backend")
        or vlm_runtime.get("actual_backend")
        or vlm_runtime.get("engine")
        or "kimi"
    )
    actual_device = (
        runtime_status.get("actual_device")
        or vlm_runtime.get("actual_device")
        or vlm_runtime.get("device")
        or "cpu"
    )
    actual_processor = (
        runtime_status.get("actual_processor")
        or vlm_runtime.get("actual_processor")
        or vlm_runtime.get("processor")
        or actual_backend
    )
    gpu_memory_used = (
        runtime_status.get("gpu_memory_used")
        or vlm_runtime.get("gpu_memory_used")
        or "unknown"
    )
    model_variant = (
        runtime_status.get("model_variant")
        or vlm_runtime.get("actual_model")
        or vlm_runtime.get("active_model")
        or vlm_runtime.get("recommended_model")
        or "unknown"
    )
    kimi_assist_mode = (
        runtime_status.get("kimi_assist_mode")
        or payload.get("kimi_assist_mode")
        or os.getenv("KIMI_ASSIST_MODE", "always")
    )
    vision_fallback = bool(
        runtime_status.get("vision_fallback")
        if "vision_fallback" in runtime_status
        else payload.get("vision_fallback", False)
    )

    return {
        "actual_backend": actual_backend,
        "actual_device": actual_device,
        "actual_processor": actual_processor,
        "gpu_memory_used": gpu_memory_used,
        "model_variant": model_variant,
        "kimi_assist_mode": str(kimi_assist_mode),
        "vision_fallback": vision_fallback,
    }


def _coerce_question_regions(payload: Dict[str, Any]) -> List[dict]:
    regions = _as_list(payload.get("question_regions"))
    if regions:
        return regions
    return _as_list(payload.get("evidence_chain"))


def _build_stream_grade_events(payload: Dict[str, Any] | None) -> List[Dict[str, Any]]:
    payload = payload or {}
    runtime_status = _build_grading_runtime_status(payload)
    question_regions = _coerce_question_regions(payload)
    review_id = payload.get("review_id")
    homework_id = payload.get("homework_id")
    overlay_preview_url = payload.get("overlay_preview_url") or payload.get("preview_url")

    events: List[Dict[str, Any]] = [
        {
            "event": "document_preprocessed",
            "data": {
                "homework_id": homework_id,
                "review_id": review_id,
                "artifact_type": payload.get("artifact_type"),
                "runtime_status": runtime_status,
            },
        },
        {
            "event": "layout_ready",
            "data": {
                "homework_id": homework_id,
                "review_id": review_id,
                "question_count": len(question_regions),
                "runtime_status": runtime_status,
            },
        },
        {
            "event": "question_regions_ready",
            "data": {
                "homework_id": homework_id,
                "review_id": review_id,
                "question_regions": question_regions,
                "question_count": len(question_regions),
            },
        },
    ]

    for region in question_regions:
        question_payload = {
            "question_id": region.get("question_id") or region.get("evidence_id"),
            "page_index": region.get("page_index", region.get("page", 0)),
            "question_bbox_px": region.get("question_bbox_px"),
            "answer_bbox_px": region.get("answer_bbox_px"),
            "correct": region.get("correct"),
            "score": region.get("score"),
            "reason": region.get("reason"),
            "suggestion": region.get("suggestion"),
            "grading_confidence": region.get("grading_confidence"),
            "anchor_confidence": region.get("anchor_confidence"),
            "question_text_ocr": region.get("question_text_ocr"),
            "answer_text_ocr": region.get("answer_text_ocr"),
            "formula_latex": region.get("formula_latex"),
            "layout_confidence": region.get("layout_confidence"),
        }
        events.append({"event": "question_scored", "data": question_payload})
        events.append(
            {
                "event": "annotation_overlay_updated",
                "data": {
                    **question_payload,
                    "overlay_preview_url": overlay_preview_url,
                },
            }
        )

    events.append(
        {
            "event": "completed",
            "data": {
                "homework_id": homework_id,
                "review_id": review_id,
                "overlay_preview_url": overlay_preview_url,
                "native_annotation_download_url": payload.get("native_annotation_download_url"),
                "burned_overlay_download_url": payload.get("burned_overlay_download_url"),
                "runtime_status": runtime_status,
                "summary": payload.get("summary"),
                "score": payload.get("score"),
                "total_score": payload.get("total_score"),
                # 补充前端 normalizeHomeworkReviewResult 所需的全量字段
                # 缺少这些字段会导致学生的问题清单、评分卡片在 completed 后仍为空
                "issues": _as_list(payload.get("issues")),
                "issue_count": payload.get("issue_count"),
                "grading_confidence": payload.get("grading_confidence"),
                "anchor_confidence": payload.get("anchor_confidence"),
                "knowledge_tags": payload.get("knowledge_tags") or [],
                "evidence_chain": _as_list(payload.get("evidence_chain")),
                "next_actions": payload.get("next_actions") or [],
                "teacher_actions": payload.get("teacher_actions") or [],
                "annotation_objects": _as_list(payload.get("annotation_objects")),
                "artifact_type": payload.get("artifact_type"),
                "graded_filename": payload.get("graded_filename"),
                "graded_file_url": payload.get("graded_file_url"),
                "preview_url": payload.get("preview_url") or overlay_preview_url,
            },
        }
    )
    return events
