from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

from services.data.homework_review.research.layout import choose_annotation_anchor


def _safe_bbox(issue: Dict[str, Any]) -> Optional[list[float]]:
    bbox = issue.get("bbox") or issue.get("answer_bbox") or issue.get("box")
    if not isinstance(bbox, (list, tuple)) or len(bbox) < 4:
        return None
    try:
        return [round(float(bbox[0]), 4), round(float(bbox[1]), 4), round(float(bbox[2]), 4), round(float(bbox[3]), 4)]
    except (TypeError, ValueError):
        return None


def _choose_pixel_anchor(evidence_bbox: list[float]) -> list[float]:
    x0, y0, x1, y1 = evidence_bbox
    width = max(80.0, (x1 - x0) * 1.15)
    height = max(42.0, (y1 - y0) * 0.9)
    padding = max(12.0, (x1 - x0) * 0.2)
    anchor_x0 = x1 + padding
    anchor_y0 = y0
    return [
        round(anchor_x0, 4),
        round(anchor_y0, 4),
        round(anchor_x0 + width, 4),
        round(anchor_y0 + height, 4),
    ]


def build_annotation_objects(
    issues: Iterable[Dict[str, Any]],
    *,
    artifact_type: str,
) -> List[Dict[str, Any]]:
    annotations: List[Dict[str, Any]] = []

    for index, issue in enumerate(issues or []):
        evidence_bbox = _safe_bbox(issue)
        if not evidence_bbox:
            continue

        reason = str(issue.get("reason") or issue.get("message") or issue.get("description") or "需要进一步检查")
        suggestion = str(issue.get("suggestion") or issue.get("fix") or "请根据批注进行修改")

        annotations.append(
            {
                "annotation_id": f"ann_{index + 1}",
                "artifact_type": artifact_type,
                "page": int(issue.get("page", 0) or 0),
                "question_number": issue.get("question_number"),
                "question_id": issue.get("question_id") or issue.get("question_number"),
                "issue_type": issue.get("type") or "review_issue",
                "confidence": float(issue.get("confidence", 0.82) or 0.82),
                "evidence_bbox": evidence_bbox,
                "anchor_bbox": choose_annotation_anchor(evidence_bbox) if max(abs(value) for value in evidence_bbox) <= 1.5 else None,
                "anchor_bbox_px": _choose_pixel_anchor(evidence_bbox) if max(abs(value) for value in evidence_bbox) > 1.5 else None,
                "evidence_text": str(issue.get("anchor_snippet") or reason),
                "body": f"{reason} -> {suggestion}",
                "severity": issue.get("severity", "medium"),
            }
        )

    return annotations
