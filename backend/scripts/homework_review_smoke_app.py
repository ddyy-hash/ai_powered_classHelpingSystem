from __future__ import annotations

import io
import sys
from pathlib import Path
from types import SimpleNamespace

from fastapi import FastAPI
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "backend"
SMOKE_ARTIFACT_ROOT = REPO_ROOT / "output" / "smoke_route_files"
SMOKE_ARTIFACT_ROOT.mkdir(parents=True, exist_ok=True)
for entry in (str(REPO_ROOT), str(BACKEND_ROOT)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from services.data.homework_review import main as homework_review_main  # noqa: E402


def _build_pdf_bytes() -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    pdf.drawString(72, 800, "1. Explain inheritance in Java")
    pdf.drawString(88, 780, "Student answer: inheritance lets subclasses reuse behavior.")
    pdf.drawString(72, 730, "2. Define polymorphism")
    pdf.drawString(88, 710, "Student answer: one interface, many implementations.")
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def _build_png_bytes() -> bytes:
    image = Image.new("RGB", (960, 1280), color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _build_review_record(
    *,
    review_id: str,
    homework_id: str,
    student_id: str,
    original_filename: str,
    graded_filename: str,
    graded_file_url: str,
    score: float,
    total_score: float,
    course: str,
    issues: list[dict],
    review_details: dict,
):
    return SimpleNamespace(
        review_id=review_id,
        homework_id=homework_id,
        student_id=student_id,
        original_filename=original_filename,
        graded_filename=graded_filename,
        graded_file_url=graded_file_url,
        file_size=128,
        score=score,
        total_score=total_score,
        status="completed",
        course=course,
        issue_count=len(issues),
        issues_json=None,
        code_issues=issues,
        review_details=review_details,
        created_at=None,
    )


async def _fake_load_homework_review_source(homework_id: str):
    if homework_id == "smoke-img":
        return (
            SimpleNamespace(
                student_id="smoke-student",
                filename="smoke-homework.png",
                mime_type="image/png",
                course="Mathematics",
                file_url="local://smoke-homework.png",
            ),
            _build_png_bytes(),
        )

    return (
        SimpleNamespace(
            student_id="smoke-student",
            filename="smoke-homework.pdf",
            mime_type="application/pdf",
            course="Java OOP",
            file_url="local://smoke-homework.pdf",
        ),
        _build_pdf_bytes(),
    )


async def _fake_grade_homework_image_with_local_vlm(_image_bytes: bytes, _image_mime: str):
    return {
        "score": 50.0,
        "total_score": 100.0,
        "summary": "2 题中 1 题需要订正。",
        "marks": [
            {"question_number": 1, "correct": True, "bbox": [0.1, 0.12, 0.3, 0.22], "reason": "", "grading_confidence": 0.96},
            {"question_number": 2, "correct": False, "bbox": [0.1, 0.45, 0.36, 0.58], "reason": "单位漏写", "suggestion": "补全单位", "grading_confidence": 0.84},
        ],
        "issues": [{"question_number": 2, "description": "单位漏写", "suggestion": "补全单位"}],
        "vision_fallback": False,
        "vlm_runtime": {
            "engine": "transformers_qwen25vl",
            "actual_device": "cuda:0",
            "actual_model": "Qwen/Qwen2.5-VL-7B-Instruct-AWQ",
        },
        "primary_grader": "local_vlm",
        "auxiliary_grader": "kimi",
        "final_decision_source": "joint_fusion",
        "kimi_assisted": True,
        "kimi_assist_mode": "always",
        "kimi_verdict": "agree",
        "kimi_confidence": 0.92,
        "agreement_with_local": 1.0,
        "grading_trace": {"fusion_strategy": "smoke_image_pipeline", "question_count": 2},
    }


def _fake_upload_review_artifact(object_name: str, content: bytes, _content_type: str) -> str:
    filename = object_name.replace("/", "_")
    path = SMOKE_ARTIFACT_ROOT / filename
    path.write_bytes(content)
    return f"local://{filename}"


async def _fake_save_image_review_record(**kwargs):
    review_details = {
        "summary": kwargs["summary"],
        "marks": kwargs["marks"],
        "graded_image": "local://smoke-image.png",
        "overlay_preview_url": "local://smoke-image.png",
        "runtime_status": homework_review_main._build_grading_runtime_status(kwargs["vision"]),
        "primary_grader": kwargs["vision"].get("primary_grader"),
        "auxiliary_grader": kwargs["vision"].get("auxiliary_grader"),
        "kimi_assisted": kwargs["vision"].get("kimi_assisted"),
        "kimi_assist_mode": kwargs["vision"].get("kimi_assist_mode"),
        "kimi_verdict": kwargs["vision"].get("kimi_verdict"),
        "kimi_confidence": kwargs["vision"].get("kimi_confidence"),
        "agreement_with_local": kwargs["vision"].get("agreement_with_local"),
        "final_decision_source": kwargs["vision"].get("final_decision_source"),
        "grading_trace": kwargs["vision"].get("grading_trace"),
    }
    return _build_review_record(
        review_id="smoke-image-review",
        homework_id=kwargs["homework_id"],
        student_id="smoke-student",
        original_filename=kwargs["original_filename"],
        graded_filename=kwargs["graded_filename"],
        graded_file_url="local://smoke-image.png",
        score=kwargs["score"],
        total_score=kwargs["total_score"],
        course="Mathematics",
        issues=kwargs["issues"],
        review_details=review_details,
    )


async def _fake_save_document_review_record(**kwargs):
    review_details = kwargs["review_details_payload"]
    review_details.setdefault("marks", [])
    return (
        _build_review_record(
            review_id=kwargs["review_id"],
            homework_id=kwargs["homework_id"],
            student_id="smoke-student",
            original_filename=kwargs["original_filename"],
            graded_filename=kwargs["graded_filename"],
            graded_file_url=kwargs["graded_file_url"],
            score=kwargs["score"],
            total_score=kwargs["total_score"],
            course="Java OOP",
            issues=kwargs["issues"],
            review_details=review_details,
        ),
        kwargs["graded_file_url"],
    )


homework_review_main._load_homework_review_source = _fake_load_homework_review_source
homework_review_main.grade_homework_image_with_local_vlm = _fake_grade_homework_image_with_local_vlm
homework_review_main.upload_review_artifact = _fake_upload_review_artifact
homework_review_main._save_image_review_record = _fake_save_image_review_record
homework_review_main._save_document_review_record = _fake_save_document_review_record


app = FastAPI(title="Homework Review Smoke App")
app.include_router(homework_review_main.router, prefix="/api/v1")


@app.get("/health")
async def health():
    return {"ok": True}
