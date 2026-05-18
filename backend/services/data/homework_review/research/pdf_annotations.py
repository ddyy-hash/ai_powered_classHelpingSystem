from __future__ import annotations

import io
from typing import Iterable


def _fitz():
    import fitz

    return fitz


def _to_page_rect(page, bbox: Iterable[float]):
    fitz = _fitz()
    x0, y0, x1, y1 = (float(v) for v in bbox)
    width = float(page.rect.width)
    height = float(page.rect.height)
    if max(abs(x0), abs(y0), abs(x1), abs(y1)) <= 1.5:
        return fitz.Rect(x0 * width, y0 * height, x1 * width, y1 * height)
    return fitz.Rect(x0, y0, x1, y1)


def _resolve_annotation_rect(page, annotation: dict):
    for key in ("anchor_bbox_px", "anchor_bbox", "evidence_bbox_px", "evidence_bbox"):
        bbox = annotation.get(key)
        if bbox:
            return _to_page_rect(page, bbox)
    return None


def _severity_style(severity: str) -> tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]:
    palette = {
        "high": ((0.72, 0.12, 0.12), (1.0, 0.93, 0.93), (0.58, 0.08, 0.08)),
        "medium": ((0.78, 0.08, 0.08), (1.0, 0.97, 0.92), (0.64, 0.11, 0.11)),
        "low": ((0.82, 0.46, 0.0), (1.0, 0.98, 0.9), (0.52, 0.31, 0.0)),
    }
    return palette.get((severity or "medium").lower(), palette["medium"])


def _add_native_annotation(page, rect, body: str, severity: str) -> None:
    text_color, fill_color, _ = _severity_style(severity)
    note = page.add_freetext_annot(
        rect,
        body,
        fontsize=9,
        text_color=text_color,
        fill_color=fill_color,
    )
    note.set_info(content=body, title="AI Review")
    note.update()


def _add_burned_annotation(page, rect, body: str, severity: str) -> None:
    border_color, fill_color, text_color = _severity_style(severity)
    shape = page.new_shape()
    shape.draw_rect(rect)
    shape.finish(color=border_color, fill=fill_color, width=0.9)
    shape.commit()
    page.insert_textbox(
        rect,
        body,
        fontsize=8.5,
        color=text_color,
        fontname="helv",
    )


def add_annotations_to_pdf(content: bytes, annotations: list[dict], render_mode: str = "native") -> bytes:
    if not annotations:
        return content

    fitz = _fitz()
    document = fitz.open(stream=content, filetype="pdf")

    for annotation in annotations:
        page_index = int(annotation.get("page", 0) or 0)
        if page_index < 0 or page_index >= len(document):
            continue

        body = annotation.get("body", "Review annotation")
        page = document[page_index]
        rect = _resolve_annotation_rect(page, annotation)
        if rect is None:
            continue

        severity = str(annotation.get("severity", "medium"))
        if (render_mode or "native").lower() == "burned":
            _add_burned_annotation(page, rect, body, severity)
        else:
            _add_native_annotation(page, rect, body, severity)

    buffer = io.BytesIO()
    document.save(buffer)
    document.close()
    return buffer.getvalue()
