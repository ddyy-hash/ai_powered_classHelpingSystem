import json
from typing import Any, Dict, List, Optional

from services.data.homework_review.research.contracts import build_annotation_objects
from services.intelligence.student_state.main import infer_knowledge_point


ISSUE_TITLE_MAP = {
    "logic": "逻辑问题",
    "syntax": "语法问题",
    "style": "规范问题",
    "annotation": "批注建议",
    "image": "作答问题",
}


def _safe_list(value: Any) -> List[dict]:
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    return []


def _question_key(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _safe_bbox(value: Any) -> Optional[List[float]]:
    if isinstance(value, str):
        cleaned = value.strip().replace("[", "").replace("]", "").replace("(", "").replace(")", "")
        parts = [part.strip() for part in cleaned.split(",") if part.strip()]
        if len(parts) < 4:
            return None
        value = parts[:4]

    if not isinstance(value, (list, tuple)) or len(value) < 4:
        return None

    try:
        return [round(float(value[index]), 4) for index in range(4)]
    except (TypeError, ValueError):
        return None


def _extract_question_regions(raw_issues: List[Dict[str, Any]], review_details: Dict[str, Any]) -> List[Dict[str, Any]]:
    merged_sources = _safe_list(review_details.get("marks")) or raw_issues
    issue_map = {
        _question_key(issue.get("question_id") or issue.get("question_number")): issue
        for issue in raw_issues
        if _question_key(issue.get("question_id") or issue.get("question_number"))
    }

    regions: List[Dict[str, Any]] = []
    seen = set()
    for index, source in enumerate(merged_sources):
        key = _question_key(source.get("question_id") or source.get("question_number")) or f"q-{index + 1}"
        issue = issue_map.get(key, {})
        question_bbox_px = _safe_bbox(source.get("question_bbox_px")) or _safe_bbox(issue.get("question_bbox_px"))
        answer_bbox_px = (
            _safe_bbox(source.get("answer_bbox_px"))
            or _safe_bbox(issue.get("answer_bbox_px"))
            or _safe_bbox(source.get("answer_bbox"))
            or _safe_bbox(issue.get("answer_bbox"))
            or _safe_bbox(source.get("bbox"))
            or _safe_bbox(issue.get("bbox"))
        )

        region = {
            "question_id": source.get("question_id") or issue.get("question_id") or key,
            "question_number": source.get("question_number") or issue.get("question_number"),
            "page_index": int(
                source.get("page_index", source.get("page", issue.get("page_index", issue.get("page", 0)))) or 0
            ),
            "question_bbox_px": question_bbox_px,
            "answer_bbox_px": answer_bbox_px,
            "question_text_ocr": source.get("question_text_ocr") or issue.get("question_text_ocr"),
            "answer_text_ocr": source.get("answer_text_ocr") or issue.get("answer_text_ocr") or source.get("student_answer"),
            "formula_latex": source.get("formula_latex") or issue.get("formula_latex"),
            "layout_confidence": round(float(
                source.get("layout_confidence", issue.get("layout_confidence", source.get("confidence", issue.get("confidence", 0.82))))
                or 0.82
            ), 4),
            "correct": source.get("correct"),
            "score": source.get("score") if source.get("score") is not None else issue.get("score"),
            "reason": source.get("reason") or issue.get("reason") or issue.get("message") or issue.get("description"),
            "suggestion": source.get("suggestion") or issue.get("suggestion") or issue.get("fix"),
            "grading_confidence": source.get("grading_confidence") or issue.get("grading_confidence"),
            "anchor_confidence": source.get("anchor_confidence") or issue.get("anchor_confidence"),
            "decision_source": source.get("decision_source") or issue.get("decision_source"),
        }
        dedupe_key = (region["question_id"], region["page_index"])
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        regions.append(region)

    return regions


def _extract_answer_regions(question_regions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    answer_regions: List[Dict[str, Any]] = []
    for region in question_regions:
        answer_regions.append(
            {
                "question_id": region.get("question_id"),
                "page_index": region.get("page_index"),
                "answer_bbox_px": region.get("answer_bbox_px"),
                "answer_text_ocr": region.get("answer_text_ocr"),
                "formula_latex": region.get("formula_latex"),
                "layout_confidence": region.get("layout_confidence"),
            }
        )
    return answer_regions


def extract_review_issues(record: Any) -> List[dict]:
    issues_json = getattr(record, "issues_json", None)
    if issues_json:
        try:
            return _safe_list(json.loads(issues_json))
        except Exception:
            pass

    return _safe_list(getattr(record, "code_issues", None))


def infer_artifact_type(
    source_type: Optional[str] = None,
    graded_filename: Optional[str] = None,
    preview_url: Optional[str] = None,
) -> str:
    explicit = (source_type or "").strip().lower()
    if explicit in {"doc", "docx", "document"}:
        return "document"
    if explicit in {"image", "img", "png", "jpg", "jpeg", "webp"}:
        return "image"

    target = (preview_url or graded_filename or "").lower()
    if any(target.endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")):
        return "image"
    return "document"


def _normalize_location(issue: Dict[str, Any]) -> str:
    if issue.get("location"):
        return str(issue["location"])
    if issue.get("question_number") is not None:
        return f"第 {issue['question_number']} 题"
    if issue.get("line") is not None:
        return f"第 {issue['line']} 行"
    position = issue.get("position")
    if isinstance(position, dict):
        if position.get("line") is not None:
            return f"第 {position['line']} 行"
        if position.get("paragraph") is not None:
            return f"第 {position['paragraph']} 段"
    return "待定位"


def _normalize_issue(issue: Dict[str, Any]) -> Dict[str, Any]:
    issue_type = str(issue.get("type") or ("correct" if issue.get("correct") is True else "annotation")).lower()
    reason = (
        issue.get("reason")
        or issue.get("message")
        or issue.get("description")
        or issue.get("content")
        or "需要进一步检查该处作答。"
    )
    suggestion = (
        issue.get("suggestion")
        or issue.get("fix")
        or issue.get("improvement")
        or "根据批改提示修改后再尝试一次。"
    )

    title = issue.get("title") or ISSUE_TITLE_MAP.get(issue_type) or "作答问题"
    severity = issue.get("severity")
    if not severity:
        severity = "low" if issue.get("correct") is True else "medium"

    return {
        "title": title,
        "location": _normalize_location(issue),
        "type": issue_type,
        "reason": str(reason),
        "suggestion": str(suggestion),
        "severity": severity,
    }


def _score_anchor_confidence(issue: Dict[str, Any], artifact_type: str) -> float:
    if issue.get("bbox") or issue.get("anchor_bbox") or issue.get("evidence_bbox"):
        return 0.92 if artifact_type == "image" else 0.88
    if issue.get("question_number") is not None or issue.get("line") is not None or issue.get("location"):
        return 0.82
    return 0.66


def _build_evidence_chain(raw_issues: List[Dict[str, Any]], artifact_type: str) -> List[Dict[str, Any]]:
    chain: List[Dict[str, Any]] = []
    for index, issue in enumerate(raw_issues):
        knowledge_point = infer_knowledge_point(issue)
        chain.append(
            {
                "evidence_id": issue.get("question_id") or f"evidence-{index + 1}",
                "question_id": issue.get("question_id") or issue.get("question_number") or f"q-{index + 1}",
                "page_index": int(issue.get("page_index", issue.get("page", 0)) or 0),
                "knowledge_point": knowledge_point,
                "label": issue.get("title") or knowledge_point,
                "source": _normalize_location(issue),
                "reason": issue.get("reason") or issue.get("message") or issue.get("description") or "需要进一步核查这处作答。",
                "suggestion": issue.get("suggestion") or issue.get("fix") or "根据证据修正后再复习同类题。",
                "anchor_confidence": round(_score_anchor_confidence(issue, artifact_type), 4),
                "artifact_type": artifact_type,
                "question_bbox_px": _safe_bbox(issue.get("question_bbox_px")),
                "answer_bbox_px": (
                    _safe_bbox(issue.get("answer_bbox_px"))
                    or _safe_bbox(issue.get("answer_bbox"))
                    or _safe_bbox(issue.get("bbox"))
                ),
                "question_text_ocr": issue.get("question_text_ocr"),
                "answer_text_ocr": issue.get("answer_text_ocr") or issue.get("student_answer"),
                "formula_latex": issue.get("formula_latex"),
                "decision_source": issue.get("decision_source"),
                "grading_confidence": issue.get("grading_confidence"),
            }
        )
    return chain


def _build_teacher_actions(knowledge_tags: List[str], artifact_type: str) -> List[str]:
    if not knowledge_tags:
        return [
            "先复核总评与原始作答，再决定是否需要人工补充批注。",
            "如果学生重复犯错，优先布置一组同类补救练习。",
        ]

    primary = knowledge_tags[0]
    actions = [
        f"围绕“{primary}”组织一次针对性讲解或讲评。",
        f"为“{primary}”补充 1 组靶向练习，并要求学生完成错因复盘。",
    ]
    if artifact_type == "document":
        actions.append("优先让学生对照文档批注逐条修正，再提交修订版。")
    else:
        actions.append("优先让学生根据图片锚点逐题纠正，再进行同类题巩固。")
    return actions


def _score_grading_confidence(evidence_chain: List[Dict[str, Any]], issue_count: int) -> float:
    if not evidence_chain:
        return 0.58
    # 防止 anchor_confidence 全为 None 时 sum 出错
    valid_anchors = [item["anchor_confidence"] for item in evidence_chain if item.get("anchor_confidence") is not None]
    if not valid_anchors:
        return 0.58
    avg_anchor = sum(valid_anchors) / len(valid_anchors)
    issue_bonus = min(issue_count, 5) * 0.03
    return round(min(0.97, avg_anchor * 0.82 + 0.12 + issue_bonus), 4)


def normalize_review_result(raw: Dict[str, Any], source_type: Optional[str] = None) -> Dict[str, Any]:
    review_details = raw.get("review_details") or {}
    review_preview = raw.get("preview_url")
    detail_preview = review_details.get("graded_image")
    preview_url = review_preview if isinstance(review_preview, str) else None
    if not preview_url and isinstance(detail_preview, str):
        preview_url = detail_preview
    # 只保留答错/有问题的条目；correct=True 的题目不应出现在问题清单中
    issues = [_normalize_issue(issue) for issue in _safe_list(raw.get("issues")) if issue.get("correct") is not True]
    raw_issues = _safe_list(raw.get("issues"))
    artifact_type = infer_artifact_type(
        source_type=source_type,
        graded_filename=raw.get("graded_filename"),
        preview_url=preview_url or raw.get("graded_file_url"),
    )

    next_actions = raw.get("next_actions")
    if not isinstance(next_actions, list) or not next_actions:
        next_actions = [
            "先逐条阅读问题说明，再回看原作业中的对应位置。",
            "根据修改建议调整答案后，再重新提交或继续练习相似题目。",
        ]
        if artifact_type == "document":
            next_actions[0] = "先下载带批注结果，对照文档中的问题位置逐条修改。"
        if artifact_type == "image":
            next_actions[0] = "先查看批改图片中的错题标记，再逐题修正答案。"

    evidence_chain = _build_evidence_chain(raw_issues, artifact_type)
    question_regions = _extract_question_regions(raw_issues, review_details)
    answer_regions = _extract_answer_regions(question_regions)
    knowledge_tags = list(dict.fromkeys(item["knowledge_point"] for item in evidence_chain))
    anchor_confidence = round(
        sum(item["anchor_confidence"] for item in evidence_chain) / len(evidence_chain),
        4,
    ) if evidence_chain else 0.0
    grading_confidence = _score_grading_confidence(evidence_chain, len(issues))
    for item in evidence_chain:
        if item.get("grading_confidence") is None:
            item["grading_confidence"] = grading_confidence
    teacher_actions = raw.get("teacher_actions")
    if not isinstance(teacher_actions, list) or not teacher_actions:
        teacher_actions = _build_teacher_actions(knowledge_tags, artifact_type)

    runtime_status = raw.get("runtime_status") if isinstance(raw.get("runtime_status"), dict) else review_details.get("runtime_status", {})
    overlay_preview_url = raw.get("overlay_preview_url") or review_details.get("overlay_preview_url")
    native_annotation_download_url = raw.get("native_annotation_download_url") or review_details.get("native_annotation_download_url")
    burned_overlay_download_url = raw.get("burned_overlay_download_url") or review_details.get("burned_overlay_download_url")
    grading_trace = raw.get("grading_trace") if isinstance(raw.get("grading_trace"), dict) else review_details.get("grading_trace", {})

    return {
        **raw,
        "artifact_type": artifact_type,
        "preview_url": preview_url if artifact_type == "image" else raw.get("preview_url"),
        "primary_grader": raw.get("primary_grader") if raw.get("primary_grader") is not None else review_details.get("primary_grader"),
        "auxiliary_grader": raw.get("auxiliary_grader") if raw.get("auxiliary_grader") is not None else review_details.get("auxiliary_grader"),
        "kimi_assisted": raw.get("kimi_assisted") if raw.get("kimi_assisted") is not None else review_details.get("kimi_assisted", False),
        "kimi_assist_mode": raw.get("kimi_assist_mode") if raw.get("kimi_assist_mode") is not None else review_details.get("kimi_assist_mode"),
        "kimi_verdict": raw.get("kimi_verdict") if raw.get("kimi_verdict") is not None else review_details.get("kimi_verdict"),
        "kimi_confidence": raw.get("kimi_confidence") if raw.get("kimi_confidence") is not None else review_details.get("kimi_confidence"),
        "kimi_reasoning": raw.get("kimi_reasoning") if raw.get("kimi_reasoning") is not None else review_details.get("kimi_reasoning"),
        "agreement_with_local": raw.get("agreement_with_local") if raw.get("agreement_with_local") is not None else review_details.get("agreement_with_local"),
        "final_decision_source": raw.get("final_decision_source") if raw.get("final_decision_source") is not None else review_details.get("final_decision_source"),
        "issues": issues,
        "issue_count": raw.get("issue_count") if raw.get("issue_count") is not None else len(issues),
        "next_actions": next_actions,
        "annotation_objects": build_annotation_objects(raw_issues, artifact_type=artifact_type),
        "question_regions": question_regions,
        "answer_regions": answer_regions,
        "knowledge_tags": knowledge_tags,
        "evidence_chain": evidence_chain,
        "anchor_confidence": anchor_confidence,
        "grading_confidence": grading_confidence,
        "confidence": grading_confidence,
        "teacher_actions": teacher_actions,
        "grading_trace": grading_trace,
        "overlay_preview_url": overlay_preview_url or (preview_url if artifact_type == "image" else None),
        "native_annotation_download_url": native_annotation_download_url,
        "burned_overlay_download_url": burned_overlay_download_url or (raw.get("graded_file_url") if artifact_type == "document" else None),
        "runtime_status": runtime_status,
        "actual_backend": runtime_status.get("actual_backend") if isinstance(runtime_status, dict) else None,
        "actual_device": runtime_status.get("actual_device") if isinstance(runtime_status, dict) else None,
        "actual_processor": runtime_status.get("actual_processor") if isinstance(runtime_status, dict) else None,
        "gpu_memory_used": runtime_status.get("gpu_memory_used") if isinstance(runtime_status, dict) else None,
        "model_variant": runtime_status.get("model_variant") if isinstance(runtime_status, dict) else None,
        "vision_fallback": runtime_status.get("vision_fallback") if isinstance(runtime_status, dict) else review_details.get("vision_fallback"),
    }


def serialize_review_record(record: Any, source_type: Optional[str] = None) -> Dict[str, Any]:
    review_details = getattr(record, "review_details", None) or {}
    raw = {
        "review_id": getattr(record, "review_id", None),
        "homework_id": getattr(record, "homework_id", None),
        "student_id": getattr(record, "student_id", None),
        "original_filename": getattr(record, "original_filename", None),
        "graded_filename": getattr(record, "graded_filename", None),
        "graded_file_url": getattr(record, "graded_file_url", None),
        "file_size": getattr(record, "file_size", None),
        "score": getattr(record, "score", None),
        "total_score": getattr(record, "total_score", None),
        "status": getattr(record, "status", None),
        "course": getattr(record, "course", None),
        "issue_count": getattr(record, "issue_count", None),
        "issues": extract_review_issues(record),
        "summary": review_details.get("summary") or getattr(record, "summary", None),
        "review_details": review_details,
        "primary_grader": review_details.get("primary_grader"),
        "auxiliary_grader": review_details.get("auxiliary_grader"),
        "kimi_assisted": review_details.get("kimi_assisted", False),
        "kimi_assist_mode": review_details.get("kimi_assist_mode"),
        "kimi_verdict": review_details.get("kimi_verdict"),
        "kimi_confidence": review_details.get("kimi_confidence"),
        "kimi_reasoning": review_details.get("kimi_reasoning"),
        "agreement_with_local": review_details.get("agreement_with_local"),
        "final_decision_source": review_details.get("final_decision_source"),
        "created_at": record.created_at.isoformat() if getattr(record, "created_at", None) else None,
    }
    return normalize_review_result(raw, source_type=source_type)
