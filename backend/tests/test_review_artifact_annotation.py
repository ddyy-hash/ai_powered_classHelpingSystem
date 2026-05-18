import io

import pytest
pytest.importorskip("reportlab")
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from services.data.homework_review.main import annotate_review_artifact


def _build_pdf_bytes() -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    pdf.drawString(72, 800, "Question 1: Explain inheritance in Java.")
    pdf.drawString(72, 780, "Student answer: inheritance is object copying.")
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def test_annotate_review_artifact_uses_pdf_writer_for_pdf_inputs():
    pdf_bytes = _build_pdf_bytes()
    annotated_bytes, graded_filename, content_type = annotate_review_artifact(
        pdf_bytes,
        "assignment.pdf",
        issues=[
            {
                "page": 0,
                "question_number": 1,
                "reason": "概念错误",
                "suggestion": "继承不是对象复制",
                "bbox": [0.2, 0.12, 0.5, 0.2],
            }
        ],
        course="Java",
    )

    assert graded_filename.endswith(".pdf")
    assert content_type == "application/pdf"
    assert annotated_bytes.startswith(b"%PDF")
