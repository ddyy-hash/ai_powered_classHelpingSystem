import io

import pytest
pytest.importorskip("reportlab")
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

fitz = pytest.importorskip("fitz")

from services.data.homework_review.research.pdf_annotations import add_annotations_to_pdf


def _build_pdf_bytes() -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    pdf.drawString(72, 800, "Question 1: Explain inheritance in Java.")
    pdf.drawString(72, 780, "Student answer: inheritance is object copying.")
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def test_add_annotations_to_pdf_writes_native_pdf_annotations():
    raw_pdf = _build_pdf_bytes()
    annotated_pdf = add_annotations_to_pdf(
        raw_pdf,
        [
            {
                "page": 0,
                "anchor_bbox": [0.62, 0.12, 0.9, 0.2],
                "body": "Concept issue -> Inheritance is not object copying.",
                "severity": "medium",
            }
        ],
    )

    doc = fitz.open(stream=annotated_pdf, filetype="pdf")
    page = doc[0]
    annotations = list(page.annots())

    assert annotations
    assert "Inheritance is not object copying" in annotations[0].info.get("content", "")


def test_add_annotations_to_pdf_supports_burned_overlay_and_pixel_bboxes():
    raw_pdf = _build_pdf_bytes()
    burned_pdf = add_annotations_to_pdf(
        raw_pdf,
        [
            {
                "page": 0,
                "anchor_bbox_px": [340, 100, 520, 160],
                "body": "Burned note: tighten the inheritance definition.",
                "severity": "medium",
            }
        ],
        render_mode="burned",
    )

    doc = fitz.open(stream=burned_pdf, filetype="pdf")
    page = doc[0]
    annotations = list(page.annots())
    page_text = page.get_text("text")

    assert not annotations
    assert "Burned note" in page_text
