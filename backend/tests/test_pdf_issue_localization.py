import pytest

pytest.importorskip("reportlab")
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from services.data.homework_review.document_understanding import localize_pdf_issues_to_blocks


def _build_pdf_bytes() -> bytes:
    import io

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    pdf.drawString(72, 800, "EngineConfig class specification")
    pdf.drawString(72, 780, "setEngineID(String engineID) mutator")
    pdf.drawString(72, 740, "Spaceship clone should deep copy engine")
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def test_localize_pdf_issues_to_blocks_matches_anchor_snippet():
    pdf_bytes = _build_pdf_bytes()
    issues = [
        {
            "description": "Missing mutator explanation",
            "severity": "medium",
            "location": "EngineConfig",
            "anchor_snippet": "setEngineID(String engineID) mutator",
            "suggestion": "Clarify the setter behavior.",
        }
    ]

    localized = localize_pdf_issues_to_blocks(pdf_bytes, issues)

    assert localized[0]["page"] == 0
    assert localized[0]["bbox"] is not None
    assert localized[0]["answer_bbox_px"] == localized[0]["bbox"]
    assert localized[0]["anchor_confidence"] > 0.8
