from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional


QUESTION_HEADER_PATTERNS = [
    re.compile(r"^\s*第\s*(\d+)\s*题[:：.\s]*(.*)$"),
    re.compile(r"^\s*(\d+)\s*[\.、\)）]\s*(.*)$"),
]


def _normalize_bbox(bbox: Any) -> Optional[List[float]]:
    if not isinstance(bbox, (list, tuple)) or len(bbox) < 4:
        return None
    try:
        return [round(float(bbox[index]), 4) for index in range(4)]
    except (TypeError, ValueError):
        return None


def _union_bboxes(bboxes: Iterable[Optional[List[float]]]) -> Optional[List[float]]:
    normalized = [bbox for bbox in bboxes if bbox]
    if not normalized:
        return None
    x0 = min(item[0] for item in normalized)
    y0 = min(item[1] for item in normalized)
    x1 = max(item[2] for item in normalized)
    y1 = max(item[3] for item in normalized)
    return [round(x0, 4), round(y0, 4), round(x1, 4), round(y1, 4)]


def _detect_question_number(text: str) -> tuple[Optional[str], str]:
    raw = (text or "").strip()
    for pattern in QUESTION_HEADER_PATTERNS:
        matched = pattern.match(raw)
        if matched:
            number = matched.group(1)
            rest = matched.group(2).strip() if matched.lastindex and matched.lastindex >= 2 else raw
            return number, rest or raw
    return None, raw


def _sorted_blocks(blocks: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    normalized: List[Dict[str, Any]] = []
    for block in blocks or []:
        if not isinstance(block, dict):
            continue
        text = str(block.get("text") or "").strip()
        if not text:
            continue
        bbox = _normalize_bbox(block.get("bbox"))
        normalized.append(
            {
                "page_index": int(block.get("page_index", 0) or 0),
                "bbox": bbox,
                "text": text,
            }
        )
    return sorted(
        normalized,
        key=lambda item: (
            item["page_index"],
            item["bbox"][1] if item["bbox"] else 0.0,
            item["bbox"][0] if item["bbox"] else 0.0,
        ),
    )


def segment_text_blocks_into_question_regions(blocks: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    regions: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None

    for block in _sorted_blocks(blocks):
        question_number, question_text = _detect_question_number(block["text"])
        if question_number is not None:
            if current is not None:
                regions.append(current)
            current = {
                "question_id": f"q-{question_number}",
                "question_number": question_number,
                "page_index": block["page_index"],
                "question_text_ocr": question_text or block["text"],
                "answer_text_ocr": "",
                "question_bbox_px": block["bbox"],
                "answer_bbox_px": None,
                "layout_confidence": 0.92 if block["bbox"] else 0.7,
                "_answer_bboxes": [],
            }
            continue

        if current is None:
            continue

        current["answer_text_ocr"] = (current["answer_text_ocr"] + "\n" + block["text"]).strip()
        if block["bbox"]:
            current["_answer_bboxes"].append(block["bbox"])
            current["answer_bbox_px"] = _union_bboxes(current["_answer_bboxes"])

    if current is not None:
        regions.append(current)

    for region in regions:
        region.pop("_answer_bboxes", None)

    return regions


def _text_blocks_from_plain_text(extracted_text: str) -> List[Dict[str, Any]]:
    blocks: List[Dict[str, Any]] = []
    for index, line in enumerate((extracted_text or "").splitlines()):
        text = line.strip()
        if not text:
            continue
        blocks.append({"page_index": 0, "bbox": None, "text": text, "_line": index})
    return blocks


def _extract_pdf_blocks(content: bytes) -> tuple[List[Dict[str, Any]], int]:
    try:
        import fitz
    except ModuleNotFoundError:
        return [], 0

    document = fitz.open(stream=content, filetype="pdf")
    blocks: List[Dict[str, Any]] = []
    for page_index, page in enumerate(document):
        for raw in page.get_text("blocks") or []:
            if len(raw) < 5:
                continue
            x0, y0, x1, y1, text = raw[:5]
            text = str(text or "").strip()
            if not text:
                continue
            blocks.append(
                {
                    "page_index": page_index,
                    "bbox": [float(x0), float(y0), float(x1), float(y1)],
                    "text": text,
                }
            )
    page_count = len(document)
    document.close()
    return blocks, page_count


def _norm_text(text: str) -> str:
    return re.sub(r"\s+", "", (text or "")).lower()


def _best_matching_pdf_block(blocks: List[Dict[str, Any]], issue: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    anchor = str(issue.get("anchor_snippet") or "").strip()
    location = str(issue.get("location") or "").strip()
    description = str(issue.get("description") or issue.get("reason") or "").strip()
    candidates = [anchor, location, description]
    normalized_candidates = [_norm_text(item) for item in candidates if item]

    for block in blocks:
        block_text = str(block.get("text") or "")
        norm_block = _norm_text(block_text)
        for candidate in normalized_candidates:
            if candidate and candidate in norm_block:
                return block

    scored: List[tuple[int, Dict[str, Any]]] = []
    for block in blocks:
        block_text = str(block.get("text") or "").lower()
        score = 0
        for raw in candidates:
            if not raw:
                continue
            for token in re.findall(r"[A-Za-z_]\w+|[\u4e00-\u9fff]{2,}", raw):
                if token.lower() in block_text:
                    score += 1
        if score:
            scored.append((score, block))
    if scored:
        scored.sort(key=lambda item: item[0], reverse=True)
        return scored[0][1]
    return None


def localize_pdf_issues_to_blocks(content: bytes, issues: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    blocks, _ = _extract_pdf_blocks(content)
    localized: List[Dict[str, Any]] = []
    for issue in issues or []:
        enriched = dict(issue)
        matched = _best_matching_pdf_block(blocks, issue) if blocks else None
        if matched and matched.get("bbox"):
            enriched["page"] = matched.get("page_index", 0)
            enriched["page_index"] = matched.get("page_index", 0)
            enriched["bbox"] = matched["bbox"]
            enriched["question_bbox_px"] = matched["bbox"]
            enriched["answer_bbox_px"] = matched["bbox"]
            enriched["anchor_confidence"] = 0.9
        localized.append(enriched)
    return localized


def build_document_question_regions(
    *,
    content: Optional[bytes],
    filename: str,
    extracted_text: str,
) -> Dict[str, Any]:
    filename_lower = (filename or "").lower()
    if filename_lower.endswith(".pdf") and content:
        blocks, page_count = _extract_pdf_blocks(content)
        regions = segment_text_blocks_into_question_regions(blocks)
        if regions:
            return {"question_regions": regions, "page_count": page_count}

    plain_text_blocks = _text_blocks_from_plain_text(extracted_text)
    regions = segment_text_blocks_into_question_regions(plain_text_blocks)
    if not regions and extracted_text.strip():
        regions = [
            {
                "question_id": "q-1",
                "question_number": "1",
                "page_index": 0,
                "question_text_ocr": extracted_text.strip().splitlines()[0].strip(),
                "answer_text_ocr": extracted_text.strip(),
                "question_bbox_px": None,
                "answer_bbox_px": None,
                "layout_confidence": 0.55,
            }
        ]

    return {"question_regions": regions, "page_count": 1}
