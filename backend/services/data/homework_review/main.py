"""作业批改服务 - AI自动批改作业并添加docx批注"""

import asyncio

import os
import re
import uuid
import hashlib
import io
import zipfile
import json
import base64
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import Column, String, Integer, DateTime, Text, Float
from sqlalchemy.dialects.postgresql import UUID, JSONB
from common.models.response import ResponseModel
from common.core.config import settings
from services.base.model_credentials.runtime import resolve_provider_runtime_settings
from common.database.postgresql import Base, AsyncSessionLocal
from docx.oxml import OxmlElement
try:
    from minio import Minio
    from minio.error import S3Error
except ModuleNotFoundError:  # pragma: no cover - optional in lightweight test envs
    Minio = None

    class S3Error(Exception):
        pass
from services.data.homework.main import Homework as Homework, read_homework_local
from services.data.homework_review.document_understanding import (
    build_document_question_regions,
    localize_pdf_issues_to_blocks,
)
from services.data.homework_review.excel_step_grader import grade_excel_report_against_assignment
from services.data.homework_review.reference_rag import (
    build_teacher_reference_records_from_docx,
    course_reference_filename,
    load_reference_records,
    save_reference_records,
)
from services.data.homework_review.research.contracts import build_annotation_objects
from services.data.homework_review.research.pdf_annotations import add_annotations_to_pdf
from services.data.homework_review.review_result import normalize_review_result, serialize_review_record
from services.adapt.gateway.notifier import notify_dingtalk_homework_review_completed
from services.intelligence.evaluate.main import apply_mastery_signals, build_mastery_signals_from_review
from services.data.course.main import resolve_course_name as _resolve_hw_course_name
from services.data.homework_review.streaming_contracts import (
    _build_grading_runtime_status,
    _build_stream_grade_events,
)

# Qwen 适配层导入，由 `USE_QWEN` 环境变量控制
try:
    from services.data.homework_review.qwen_homework_adapter import (
        grade_question_with_qwen,
        is_qwen_enabled,
    )
    from common.integration.qwen_client import QwenClient
    QWEN_ADAPTER_AVAILABLE = True
except ImportError:

    QWEN_ADAPTER_AVAILABLE = False


router = APIRouter(prefix="/homework_review", tags=["homework-review"])

BUCKET_REVIEW = "homework-reviews"
LOCAL_REVIEW_URL_PREFIX = "local://"


# SQLAlchemy 模型，字段与现有数据库结构保持一致
class HomeworkReview(Base):
    __tablename__ = "homework_reviews"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    review_id = Column("review_id", String(255), unique=True, index=True, nullable=True)
    homework_id = Column("homework_id", String(255), nullable=False, index=True)
    student_id = Column("student_id", String(255), nullable=False, index=True)
    original_filename = Column("original_filename", String(500), nullable=True)
    graded_filename = Column("graded_filename", String(500), nullable=True)
    graded_file_url = Column("graded_file_url", Text, nullable=True)
    file_size = Column("file_size", Integer, nullable=True)
    score = Column("score", Float, nullable=True)
    total_score = Column("total_score", Float, nullable=True)
    status = Column("grading_status", String(50), default="pending")  # DB uses grading_status
    course = Column("course", String(100), nullable=True)
    issue_count = Column("issue_count", Integer, default=0)
    issues_json = Column("issues_json", Text, nullable=True)
    code_issues = Column("code_issues", JSONB, nullable=True)
    original_content = Column("original_content", Text, nullable=True)
    grading_model = Column("grading_model", String(100), nullable=True)
    grading_time = Column("grading_time", DateTime, nullable=True)
    review_details = Column("review_details", JSONB, nullable=True)
    created_at = Column("created_at", DateTime, default=datetime.utcnow)
    updated_at = Column("updated_at", DateTime, default=datetime.utcnow)


def get_minio_client() -> Minio:
    if Minio is None:
        raise RuntimeError("minio package is not installed")
    return Minio(
        settings.MINIO_ENDPOINT,
        access_key=settings.MINIO_ACCESS_KEY,
        secret_key=settings.MINIO_SECRET_KEY,
        secure=settings.MINIO_SECURE
    )


def ensure_bucket():
    try:
        client = get_minio_client()
        if not client.bucket_exists(BUCKET_REVIEW):
            client.make_bucket(BUCKET_REVIEW)
    except Exception:
        pass


def local_review_root() -> Path:
    path = Path(__file__).resolve().parents[3] / "local_storage" / "homework_review"
    path.mkdir(parents=True, exist_ok=True)
    return path


async def _trigger_incremental_exercises(student_id: str, review_payload: dict) -> None:
    """批改完成后，根据薄弱知识点自动生成增量练习并写入数据库。"""
    try:
        if not student_id or student_id == "anonymous":
            return
        issues = review_payload.get("issues") or []
        # 提取错误知识点：`issues` 里可能使用 `knowledge_point`、`topic` 或 `location` 字段
        weak_kps: list[str] = []
        seen_kps: set[str] = set()
        for iss in issues:
            kp = (
                iss.get("knowledge_point")
                or iss.get("topic")
                or iss.get("location")   # 批改结果中的 `location` 往往是类名或方法名，也可视作薄弱点
                or ""
            )
            # 过滤过长或疑似乱码的 `location`
            if kp and len(kp) <= 30 and kp not in seen_kps:
                seen_kps.add(kp)
                weak_kps.append(kp)
            if len(weak_kps) >= 5:
                break

        if not weak_kps:
            return

        course = review_payload.get("course") or review_payload.get("course_name") or ""
        # 解析课程名，`course` 可能是课程标识或中文全名
        resolved_course = _resolve_hw_course_name(course) if course else ""

        from services.intelligence.exercise.main import generate_exercises, ExerciseGenerateRequest
        req = ExerciseGenerateRequest(
            student_id=student_id,
            weak_points=weak_kps,
            difficulty="easy",
            count=min(len(weak_kps) * 2, 5),
            course_name=resolved_course or None,
        )
        await generate_exercises(req)
    except Exception:
        pass


def save_review_local(object_name: str, content: bytes) -> str:
    safe = object_name.replace("\\", "/").strip("/")
    path = local_review_root() / safe
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return f"{LOCAL_REVIEW_URL_PREFIX}{safe}"


def upload_review_artifact(object_name: str, content: bytes, content_type: str) -> str:
    client = get_minio_client()
    try:
        client.put_object(
            BUCKET_REVIEW,
            object_name,
            io.BytesIO(content),
            length=len(content),
            content_type=content_type,
        )
        return f"http://{settings.MINIO_ENDPOINT}/{BUCKET_REVIEW}/{object_name}"
    except Exception:
        return save_review_local(object_name, content)


def is_pdf_file(filename: str, content: bytes) -> bool:
    if (filename or "").lower().endswith(".pdf"):
        return True
    return bool(content[:4] == b"%PDF")


def annotate_review_artifact(content: bytes, original_filename: str, issues: List[dict], course: str = "Java OOP") -> tuple[bytes, str, str]:
    base_name = original_filename.rsplit(".", 1)[0] if "." in original_filename else original_filename

    if is_pdf_file(original_filename, content):
        annotation_objects = build_annotation_objects(issues, artifact_type="document")
        graded_content = add_annotations_to_pdf(content, annotation_objects)
        return graded_content, f"{base_name}_批改.pdf", "application/pdf"

    graded_content = add_comments_to_docx(content, issues, course)
    return (
        graded_content,
        f"{base_name}_批改.docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


def build_pdf_review_artifacts(content: bytes, original_filename: str, issues: List[dict]) -> dict:
    base_name = original_filename.rsplit(".", 1)[0] if "." in original_filename else original_filename
    annotation_objects = build_annotation_objects(issues, artifact_type="document")
    native_bytes = add_annotations_to_pdf(content, annotation_objects, render_mode="native")
    burned_bytes = add_annotations_to_pdf(content, annotation_objects, render_mode="burned")
    return {
        "native": {
            "content": native_bytes,
            "filename": f"{base_name}_Kimi原生批注.pdf",
            "content_type": "application/pdf",
        },
        "burned": {
            "content": burned_bytes,
            "filename": f"{base_name}_Kimi烧录批注.pdf",
            "content_type": "application/pdf",
        },
    }


def detect_homework_image_mime(mime_type: Optional[str], filename: str) -> Optional[str]:
    """Return canonical image/* mime for homework sheets, or None."""
    m = (mime_type or "").lower().split(";")[0].strip()
    if m in ("image/jpg",):
        m = "image/jpeg"
    if m in ("image/jpeg", "image/png", "image/webp", "image/gif", "image/bmp"):
        return m
    ext = (os.path.splitext(filename or "")[1] or "").lower()
    return {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".gif": "image/gif",
        ".bmp": "image/bmp",
    }.get(ext)


def _clamp01(v: float, lo: float = 0.02, hi: float = 0.98) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return (lo + hi) / 2
    return max(lo, min(hi, x))


def normalize_homework_image_bytes(image_bytes: bytes) -> tuple[bytes, str]:
    """
    应用 EXIF 方向校正，使像素宽高与「肉眼所见」一致。
    避免模型按正确朝向理解图像，而 Pillow 却在未旋转的画布上画勾叉导致整体错位。
    """
    from PIL import Image, ImageOps

    im = Image.open(io.BytesIO(image_bytes))
    im = ImageOps.exif_transpose(im)
    max_side = 1280
    if max(im.size) > max_side:
        im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    fmt = (im.format or "PNG").upper()
    if fmt in ("JPEG", "JPG", "PNG", "BMP", "GIF"):
        im = im.convert("RGB")
        im.save(out, format="JPEG", quality=80, optimize=True, progressive=True)
        return out.getvalue(), "image/jpeg"
    if fmt == "WEBP":
        im.save(out, format="WEBP", quality=82)
        return out.getvalue(), "image/webp"
    im.save(out, format="PNG", optimize=True)
    return out.getvalue(), "image/png"


def _coerce_bbox_values(bb: object) -> Optional[tuple[float, float, float, float]]:
    if isinstance(bb, str):
        cleaned = bb.strip().replace("[", "").replace("]", "").replace("(", "").replace(")", "")
        parts = [part.strip() for part in cleaned.split(",") if part.strip()]
        if len(parts) >= 4:
            try:
                return tuple(float(parts[i]) for i in range(4))
            except (TypeError, ValueError):
                return None
        return None

    if isinstance(bb, (list, tuple)) and len(bb) >= 4:
        try:
            return tuple(float(bb[i]) for i in range(4))
        except (TypeError, ValueError):
            return None
    return None


def _bbox_to_norm01(mk: dict, width: int, height: int) -> Optional[tuple[float, float, float, float]]:
    values = _coerce_bbox_values(mk.get("bbox") or mk.get("answer_bbox") or mk.get("box"))
    if values is None or width <= 0 or height <= 0:
        return None

    x0, y0, x1, y1 = values
    if max(abs(x0), abs(y0), abs(x1), abs(y1)) <= 1.5:
        nx0, ny0, nx1, ny1 = x0, y0, x1, y1
    else:
        nx0, ny0, nx1, ny1 = x0 / width, y0 / height, x1 / width, y1 / height

    x0, y0, x1, y1 = _clamp01(nx0), _clamp01(ny0), _clamp01(nx1), _clamp01(ny1)
    if x1 < x0:
        x0, x1 = x1, x0
    if y1 < y0:
        y0, y1 = y1, y0
    return x0, y0, x1, y1


def _mark_center_from_dict(mk: dict, index: int, total: int, width: int, height: int) -> Optional[tuple[float, float]]:
    """
    从单条 mark 解析绘制中心 (nx, ny)，优先使用手写答案 bbox，其次 nx/ny，最后按题序兜底。
    """
    norm_bbox = _bbox_to_norm01(mk, width, height)
    if norm_bbox is not None:
        x0, y0, x1, y1 = norm_bbox
        correct = _normalize_correct_flag(mk.get("correct"))
        if correct is None:
            correct = True
        if correct:
            # 勾：放在该题手写区域右侧略偏外，垂直取区域中线
            pad = 0.012
            cx = min(0.97, x1 + pad)
            cy = (y0 + y1) / 2
        else:
            # 叉：落在手写答案区域中心，避免飘到邻题
            cx = (x0 + x1) / 2
            cy = (y0 + y1) / 2
        return cx, cy

    nx = mk.get("nx")
    ny = mk.get("ny")
    if nx is not None and ny is not None:
        return _clamp01(nx), _clamp01(ny)

    correct = _normalize_correct_flag(mk.get("correct"))
    if correct is None:
        correct = True
    if correct:
        return None

    n = max(total, 1)
    ny = 0.12 + (index + 0.5) * (0.76 / n)
    nx = 0.88 if correct else 0.5
    return nx, ny


def _norm_bbox01(mk: dict, width: int, height: int) -> Optional[tuple[float, float, float, float]]:
    return _bbox_to_norm01(mk, width, height)


def draw_grade_marks_on_image(image_bytes: bytes, marks: List[dict]) -> bytes:
    """Overlay red check / cross on homework image using Pillow (RGBA composite).

    错题：红叉 + 半透明描边红字批注，无实心白底；若有 bbox，批注放在手写框下方，减少遮挡。
    """
    from PIL import Image, ImageDraw, ImageFont
    import textwrap

    im = Image.open(io.BytesIO(image_bytes)).convert("RGBA")
    overlay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    w, h = im.size
    stroke = max(3, int(min(w, h) * 0.005))
    arm = max(14, int(min(w, h) * 0.032))
    red = (230, 30, 40, 255)
    label_red = (215, 35, 45, 255)
    # 深色描边保证浅底试卷上可读，且不盖死原笔迹
    outline = (25, 25, 25, 200)

    # 尝试加载中文字体
    font_path = None
    try:
        import os
        font_candidates = [
            "C:/Windows/Fonts/msyh.ttc",
            "C:/Windows/Fonts/simsun.ttc",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
            "/System/Library/Fonts/PingFang.ttc",
        ]
        for fp in font_candidates:
            if os.path.exists(fp):
                font_path = fp
                break
    except Exception:
        pass

    if font_path:
        try:
            font_size = max(12, int(min(w, h) * 0.019))
            font = ImageFont.truetype(font_path, font_size)
            small_font = ImageFont.truetype(font_path, max(11, int(font_size * 0.88)))
        except Exception:
            font = ImageFont.load_default()
            small_font = ImageFont.load_default()
            font_size = 12
    else:
        font = ImageFont.load_default()
        small_font = ImageFont.load_default()
        font_size = 12

    sw_reason = max(1, min(3, font_size // 12))
    sw_label = max(1, min(2, font_size // 14))

    n = max(len(marks), 1)
    pad = max(3, int(min(w, h) * 0.006))

    for i, mk in enumerate(marks):
        correct = _normalize_correct_flag(mk.get("correct"))
        if correct is None:
            correct = True
        center = _mark_center_from_dict(mk, i, n, w, h)
        if center is None:
            continue
        nx, ny = center
        cx = nx * w
        cy = ny * h
        reason = mk.get("reason", "") or ""

        if correct:
            green = (0, 180, 80, 255)
            p1 = (cx - arm * 0.85, cy)
            p2 = (cx - arm * 0.15, cy + arm * 0.55)
            p3 = (cx + arm * 0.9, cy - arm * 0.65)
            draw.line([p1, p2], fill=green, width=stroke)
            draw.line([p2, p3], fill=green, width=stroke)
        else:
            d = arm * 0.55
            draw.line([(cx - d, cy - d), (cx + d, cy + d)], fill=red, width=stroke)
            draw.line([(cx - d, cy + d), (cx + d, cy - d)], fill=red, width=stroke)

            try:
                _bb = small_font.getbbox("国")
                _lh = _bb[3] - _bb[1]
            except Exception:
                _lh = int(min(w, h) * 0.024)
            line_height = max(_lh + 2, int(min(w, h) * 0.022))

            nb = _norm_bbox01(mk, w, h)
            if reason and reason.strip():
                reason_text = str(reason).strip()
                if len(reason_text) > 56:
                    reason_text = reason_text[:54] + "..."

                lines = textwrap.wrap(reason_text, width=22)
                if not lines:
                    lines = [reason_text[:22]]

                if nb:
                    x0p, y0p, x1p, y1p = nb
                    text_x = max(pad, x0p * w)
                    line_y0 = min(h - line_height * len(lines[:3]) - pad, y1p * h + pad)
                else:
                    text_x = max(pad, cx - arm * 0.2)
                    line_y0 = cy + arm * 1.15

                for line_idx, line_text in enumerate(lines[:3]):
                    line_y = line_y0 + line_idx * line_height
                    if line_y >= h - pad - 2:
                        break
                    draw.text(
                        (text_x, line_y),
                        line_text,
                        fill=label_red,
                        font=small_font,
                        stroke_width=sw_reason,
                        stroke_fill=outline,
                    )

            qn = mk.get("question_number")
            if qn is not None:
                qn_text = f"第{int(qn)}题"
                if nb:
                    qn_x = max(pad, nb[0] * w)
                    qn_y = max(pad, nb[1] * h - line_height - pad)
                else:
                    qn_x = max(pad, cx - arm * 1.2)
                    qn_y = max(pad, cy - arm * 1.35 - line_height)
                draw.text(
                    (qn_x, qn_y),
                    qn_text,
                    fill=red,
                    font=font,
                    stroke_width=sw_label,
                    stroke_fill=outline,
                )

    out = Image.alpha_composite(im, overlay).convert("RGB")
    buf = io.BytesIO()
    out.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def _parse_kimi_json_content(raw_content: str) -> Optional[dict]:
    json_str = (raw_content or "").strip()
    if json_str.startswith("```"):
        lines = json_str.split("\n")
        json_str = "\n".join(lines[1:-1] if lines and lines[-1].strip() == "```" else lines[1:])
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        return None


def _is_kimi_api_configured() -> bool:
    api_key = (resolve_provider_runtime_settings("kimi").get("api_key") or "").strip()
    if not api_key:
        return False
    lowered = api_key.lower()
    return "replace-with" not in lowered and "your-kimi-key" not in lowered and "kimi-key" not in lowered


def _normalize_correct_flag(value: object) -> Optional[bool]:
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return bool(value)

    normalized = str(value).strip().lower()
    if normalized in {"正确", "对", "yes", "true", "1", "correct", "right"}:
        return True
    if normalized in {"错误", "错", "no", "false", "0", "incorrect", "wrong"}:
        return False
    return None


def _normalize_mark_entry(mark: dict) -> dict:
    entry = dict(mark or {})
    entry["correct"] = _normalize_correct_flag(entry.get("correct"))
    return entry


def _normalize_marks_list(marks: List[dict]) -> List[dict]:
    return [_normalize_mark_entry(mark) for mark in marks if isinstance(mark, dict)]


def _question_key(value: object) -> str:
    return str(value).strip()


def _build_issue_map(issues: List[dict]) -> dict[str, dict]:
    issue_map: dict[str, dict] = {}
    for issue in issues or []:
        if not isinstance(issue, dict):
            continue
        question_number = issue.get("question_number")
        if question_number is None:
            continue
        issue_map[_question_key(question_number)] = dict(issue)
    return issue_map


def _ensure_issue_from_mark(mark: dict) -> dict:
    return {
        "question_number": mark.get("question_number"),
        "type": "review_note",
        "severity": "medium",
        "description": mark.get("reason") or "该题需要复核。",
        "suggestion": mark.get("suggestion") or "请重新检查该题解题过程。",
    }


def _score_agreement_ratio(local_marks: List[dict], kimi_marks: List[dict]) -> float:
    local_map = {_question_key(item.get("question_number")): item for item in local_marks if item.get("question_number") is not None}
    kimi_map = {_question_key(item.get("question_number")): item for item in kimi_marks if item.get("question_number") is not None}
    overlap = set(local_map) & set(kimi_map)
    if not overlap:
        return 0.0

    matched = 0
    for key in overlap:
        if _normalize_correct_flag(local_map[key].get("correct")) == _normalize_correct_flag(kimi_map[key].get("correct")):
            matched += 1
    return round(matched / len(overlap), 4)


def _estimate_local_grading_confidence(local_result: dict) -> float:
    marks = _normalize_marks_list(local_result.get("marks") or [])
    confidences: List[float] = []
    for mark in marks:
        for key in ("grading_confidence", "confidence", "layout_confidence"):
            value = mark.get(key)
            if value is None:
                continue
            try:
                confidences.append(float(value))
                break
            except (TypeError, ValueError):
                continue

    if confidences:
        return round(sum(confidences) / len(confidences), 4)

    if marks and all(mark.get("bbox") or mark.get("answer_bbox") or mark.get("box") for mark in marks):
        return 0.9
    if marks:
        return 0.76
    return 0.58


def _has_subjective_question(local_result: dict) -> bool:
    subjective_types = {"subjective", "essay", "proof", "open_ended", "explanation"}
    for item in _normalize_marks_list(local_result.get("marks") or []):
        question_type = str(item.get("question_type") or "").strip().lower()
        if question_type in subjective_types:
            return True
    for issue in local_result.get("issues") or []:
        if not isinstance(issue, dict):
            continue
        question_type = str(issue.get("question_type") or "").strip().lower()
        if question_type in subjective_types:
            return True
    return False


def _should_use_kimi_assist(local_result: dict, assist_mode: Optional[str] = None) -> bool:
    mode = (assist_mode or getattr(settings, "KIMI_ASSIST_MODE", "low_conf_only") or "low_conf_only").strip().lower()
    if mode == "off":
        return False
    if mode == "always":
        return True
    if local_result.get("needs_aux_review"):
        return True
    if mode == "subjective_only":
        return _has_subjective_question(local_result)

    threshold = float(getattr(settings, "KIMI_ASSIST_MIN_CONFIDENCE", 0.85) or 0.85)
    confidence = local_result.get("grading_confidence")
    try:
        local_confidence = float(confidence) if confidence is not None else _estimate_local_grading_confidence(local_result)
    except (TypeError, ValueError):
        local_confidence = _estimate_local_grading_confidence(local_result)

    if mode == "low_conf_only":
        return local_confidence < threshold

    return local_confidence < threshold or _has_subjective_question(local_result)


def _fuse_image_grade_results(local_result: dict, kimi_result: dict) -> dict:
    local_marks = _normalize_marks_list(local_result.get("marks") or [])
    kimi_marks = _normalize_marks_list(kimi_result.get("marks") or [])
    local_issue_map = _build_issue_map(local_result.get("issues") or [])
    kimi_issue_map = _build_issue_map(kimi_result.get("issues") or [])
    local_map = {_question_key(item.get("question_number")): item for item in local_marks if item.get("question_number") is not None}
    kimi_map = {_question_key(item.get("question_number")): item for item in kimi_marks if item.get("question_number") is not None}

    ordered_keys: List[str] = []
    for source in (local_marks, kimi_marks):
        for item in source:
            question_number = item.get("question_number")
            if question_number is None:
                continue
            key = _question_key(question_number)
            if key not in ordered_keys:
                ordered_keys.append(key)

    fused_marks: List[dict] = []
    fused_issues: List[dict] = []
    issue_keys_added: set[str] = set()

    for key in ordered_keys:
        local_mark = local_map.get(key)
        kimi_mark = kimi_map.get(key)
        base = dict(local_mark or kimi_mark or {})
        local_correct = _normalize_correct_flag(local_mark.get("correct")) if local_mark else None
        kimi_correct = _normalize_correct_flag(kimi_mark.get("correct")) if kimi_mark else None

        if local_mark and kimi_mark:
            if local_correct == kimi_correct:
                final_correct = local_correct
                decision_source = "local_kimi_consensus"
            else:
                final_correct = kimi_correct if kimi_correct is not None else local_correct
                decision_source = "kimi_override"
        elif kimi_mark:
            final_correct = kimi_correct
            decision_source = "kimi_only"
        else:
            final_correct = local_correct
            decision_source = "local_only"

        if kimi_mark:
            for field in ("reason", "student_answer", "suggestion"):
                if kimi_mark.get(field):
                    base[field] = kimi_mark[field]

        for source_mark in (local_mark, kimi_mark):
            if not source_mark:
                continue
            for field in ("bbox", "answer_bbox", "box"):
                if source_mark.get(field):
                    base[field] = source_mark[field]
                    break
            if base.get("bbox") or base.get("answer_bbox") or base.get("box"):
                break

        base["correct"] = final_correct
        base["decision_source"] = decision_source
        fused_marks.append(base)

        issue = kimi_issue_map.get(key) or local_issue_map.get(key)
        if final_correct is False:
            issue = issue or _ensure_issue_from_mark(base)
            issue_key = _question_key(issue.get("question_number"))
            if issue_key not in issue_keys_added:
                fused_issues.append(issue)
                issue_keys_added.add(issue_key)

    total_score = float(local_result.get("total_score") or kimi_result.get("total_score") or 100)
    local_score = float(local_result.get("score", 0))
    kimi_score = float(kimi_result.get("score", 0))
    fused_score = round(local_score * 0.45 + kimi_score * 0.55, 2) if local_score and kimi_score else float(kimi_score or local_score or total_score)
    agreement_with_local = _score_agreement_ratio(local_marks, kimi_marks)
    kimi_verdict = "agree" if agreement_with_local >= 0.999 else ("mixed" if agreement_with_local >= 0.5 else "override")
    # 修正：两模型越一致，置信度越高；分歧越大，置信度越低
    # 例如 `agreement=1.0` 时 `confidence≈0.75`，`agreement=0.0` 时 `confidence≈0.55`
    kimi_confidence = round(float(kimi_result.get("kimi_confidence", max(0.55, min(0.98, 0.55 + agreement_with_local * 0.2)))), 4)

    return {
        "score": fused_score,
        "total_score": total_score,
        "summary": kimi_result.get("summary") or local_result.get("summary") or f"得分 {fused_score}/{total_score}",
        "marks": fused_marks,
        "issues": fused_issues,
        "vision_fallback": False,
        "primary_grader": "local_vlm",
        "auxiliary_grader": "kimi",
        "final_decision_source": "joint_fusion",
        "kimi_assisted": True,
        "agreement_with_local": agreement_with_local,
        "kimi_verdict": kimi_verdict,
        "kimi_confidence": kimi_confidence,
        "kimi_reasoning": kimi_result.get("summary") or kimi_result.get("kimi_reasoning"),
        "kimi_review": {
            "score": kimi_score,
            "total_score": float(kimi_result.get("total_score") or total_score),
            "summary": kimi_result.get("summary"),
            "marks": kimi_marks,
            "issues": kimi_result.get("issues") or [],
        },
        "local_review": {
            "score": local_score,
            "total_score": float(local_result.get("total_score") or total_score),
            "summary": local_result.get("summary"),
            "marks": local_marks,
            "issues": local_result.get("issues") or [],
        },
        "grading_trace": {
            "fusion_strategy": "weighted_score_kimi_override_on_conflict",
            "agreement_with_local": agreement_with_local,
            "question_count": len(fused_marks),
            "kimi_verdict": kimi_verdict,
        },
    }


async def kimi_grade_homework_image(image_bytes: bytes, image_mime: str) -> dict:
    """
    Vision model: judge each question, return marks with normalized positions for overlay.
    """
    from common.integration.kimi import kimi_client

    b64 = base64.b64encode(image_bytes).decode("ascii")
    mime = image_mime if image_mime.startswith("image/") else "image/jpeg"
    data_uri = f"data:{mime};base64,{b64}"

    model = settings.KIMI_MODEL
    if not kimi_client.is_vision_model(model):
        model = "kimi-k2.5"

    system_prompt = (
        "你是专业阅卷教师。请仔细观察试卷/作业照片：识别印刷题干与学生手写答案，逐题判断对错。\n"
        "只输出一个 JSON 对象，不要 markdown 代码块，不要其它说明文字。结构如下：\n"
        '{"score":<0-100>,"total_score":100,"summary":"<一句总评>",'
        '"marks":[{"question_number":<整数题号>,"correct":<true|false>,'
        '"student_answer":"<识别出的作答要点>",'
        '"bbox":[x0,y0,x1,y1],'
        '"nx":<0-1小数>,"ny":<0-1小数>,'
        '"reason":"<错误原因分析，答错时必须给出具体错误原因，如：计算错误、公式记错、步骤不完整、单位遗漏等；答对时填"">"}],'
        '"issues":[{"description":"...","severity":"error|warning|info",'
        '"location":"第X题","anchor_snippet":"","suggestion":"..."}]}\n'
        "bbox（强烈推荐）：该题「学生手写答案」在图中的轴对齐外接矩形，归一化坐标 "
        "[x0,y0,x1,y1]，其中 x 为横向比例(0=左,1=右)，y 为纵向比例(0=上,1=下)；"
        "必须紧贴手写笔迹范围，勿把整页或整道大题印刷区框进去。\n"
        "若无法可靠给出 bbox，则用 nx、ny 表示勾/叉中心点：答对时放在手写答案右侧空白、与答案行同高；"
        "答错时放在错误手写区域的几何中心。\n"
        "【重要】reason 字段填写规则：\n"
        "- 答错时必须给出简短精炼的错误原因（10-30字），例如：\n"
        "  * \"计算错误：应为 3.14×5²=78.5\"\n"
        "  * \"公式记错：应使用勾股定理 a²+b²=c²\"\n"
        "  * \"步骤缺失：未写受力分析过程\"\n"
        "  * \"单位错误：未标注 SI 国际单位\"\n"
        "  * \"符号写反：负号遗漏导致符号错误\"\n"
        "- 答对时 reason 字段留空字符串。\n"
        "禁止在试卷头部成绩汇总表、密封线、页眉页脚或与本题无关的空白处标注勾叉；"
        "不要为「总分」「得分」表格单元格单独画叉，除非那格内确有手写作答。\n"
        "issues 与错题对应；无问题时 issues 可为空数组。"
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": [
                kimi_client.build_image_url_block(data_uri, detail="high"),
                kimi_client.build_text_block("请批改这份作业图片，严格按 JSON 输出。"),
            ],
        },
    ]

    kimi_result = await kimi_client.chat(
        messages=messages,
        model=model,
        temperature=0.2,
        max_tokens=16384,  # 增大至16K，防止复杂作业输出被截断
    )

    issues: List[dict] = []
    marks: List[dict] = []
    score = 100.0
    total_score = 100.0
    summary = ""

    if "choices" in kimi_result and kimi_result["choices"]:
        raw_content = kimi_result["choices"][0]["message"]["content"]
        parsed = _parse_kimi_json_content(raw_content)
        if parsed:
            score = float(parsed.get("score", 100))
            total_score = float(parsed.get("total_score", 100))
            summary = str(parsed.get("summary", "")).strip() or f"得分 {score}/{total_score}"
            marks = parsed.get("marks") or []
            issues = parsed.get("issues") or []
            if not issues and marks:
                for mk in marks:
                    qn = mk.get("question_number", "?")
                    if not mk.get("correct", True):
                        issues.append(
                            {
                                "description": f"第 {qn} 题作答有误",
                                "severity": "error",
                                "location": f"第 {qn} 题",
                                "anchor_snippet": "",
                                "suggestion": str(mk.get("reason", "请订正")),
                            }
                        )
        else:
            summary = (raw_content or "")[:300]
    else:
        return {
            "error": kimi_result.get("error", "Kimi API 调用失败"),
            "detail": kimi_result.get("detail"),
            "kimi_result": kimi_result,
        }

    return {
        "score": score,
        "total_score": total_score,
        "summary": summary,
        "marks": marks,
        "issues": issues,
        "kimi_verdict": "document_reviewed",
        "kimi_confidence": round(float(parsed.get("confidence", 0.88)), 4) if parsed else 0.88,
        "kimi_reasoning": parsed.get("reasoning") if parsed else None,
        "kimi_result": kimi_result,
    }


async def grade_homework_image_with_local_vlm(image_bytes: bytes, image_mime: str) -> dict:
    local_result = await grade_homework_image_local(image_bytes, image_mime)
    if local_result.get("available"):
        assist_mode = (getattr(settings, "KIMI_ASSIST_MODE", "low_conf_only") or "low_conf_only").strip().lower()
        grading_confidence = _estimate_local_grading_confidence(local_result)
        normalized_local = {
            "score": float(local_result.get("score", 100)),
            "total_score": float(local_result.get("total_score", 100)),
            "summary": local_result.get("summary") or "本地视觉模型已完成证据定位。",
            "marks": _normalize_marks_list(local_result.get("marks") or []),
            "issues": local_result.get("issues") or [],
            "vision_fallback": False,
            "vlm_runtime": get_vlm_registry_status(),
            "vlm_result": local_result.get("raw_response") or {},
            "grading_confidence": grading_confidence,
            "primary_grader": "local_vlm",
            "auxiliary_grader": None,
            "final_decision_source": "local_only",
            "kimi_assisted": False,
            "agreement_with_local": 1.0,
            "kimi_assist_mode": assist_mode,
            "kimi_verdict": None,
            "kimi_confidence": None,
            "grading_trace": {
                "fusion_strategy": "local_only",
                "question_count": len(local_result.get("marks") or []),
                "grading_confidence": grading_confidence,
            },
        }
        if _is_kimi_api_configured() and _should_use_kimi_assist(normalized_local, assist_mode):
            kimi_result = await kimi_grade_homework_image(image_bytes, image_mime)
            if "error" not in kimi_result:
                fused = _fuse_image_grade_results(normalized_local, kimi_result)
                fused["vlm_runtime"] = get_vlm_registry_status()
                fused["vlm_result"] = local_result.get("raw_response") or {}
                fused["kimi_assist_mode"] = assist_mode
                return fused
            normalized_local["kimi_error"] = kimi_result.get("error")
        return normalized_local

    fallback = await kimi_grade_homework_image(image_bytes, image_mime)
    fallback["vision_fallback"] = True
    fallback["vlm_runtime"] = get_vlm_registry_status()
    fallback["primary_grader"] = "kimi"
    fallback["auxiliary_grader"] = None
    fallback["final_decision_source"] = "kimi_fallback"
    fallback["kimi_assisted"] = False
    fallback["agreement_with_local"] = 0.0
    fallback["kimi_assist_mode"] = (getattr(settings, "KIMI_ASSIST_MODE", "low_conf_only") or "low_conf_only").strip().lower()
    fallback["grading_trace"] = {
        "fusion_strategy": "kimi_fallback",
        "question_count": len(fallback.get("marks") or []),
    }
    return fallback


async def extract_pdf_text(content: bytes, filename: str) -> str:
    extracted = ""
    if _is_kimi_api_configured():
        try:
            from common.integration.kimi import kimi_client

            extracted = await kimi_client.extract_document_content(content, "application/pdf")
            if extracted and extracted.strip():
                return extracted.strip()
        except Exception:
            pass

    try:
        import fitz

        document = fitz.open(stream=content, filetype="pdf")
        extracted = "\n".join((page.get_text("text") or "").strip() for page in document).strip()
        document.close()
        if extracted:
            return extracted
    except Exception:
        pass

    try:
        import pdfplumber

        texts = []
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            for page in pdf.pages:
                texts.append((page.extract_text() or "").strip())
        extracted = "\n".join(item for item in texts if item).strip()
        if extracted:
            return extracted
    except Exception:
        pass

    return ""


async def extract_review_source_text(content: bytes, original_filename: str) -> str:
    if is_pdf_file(original_filename, content):
        return await extract_pdf_text(content, original_filename)
    return read_docx_text(content)


def format_homework_review_sse_event(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _read_image_dimensions(image_bytes: bytes) -> tuple[int, int]:
    from PIL import Image

    image = Image.open(io.BytesIO(image_bytes))
    return image.size


def _bbox_to_px_list(raw_bbox: object, width: int, height: int) -> Optional[List[float]]:
    values = _coerce_bbox_values(raw_bbox)
    if values is None:
        return None
    x0, y0, x1, y1 = values
    if max(abs(x0), abs(y0), abs(x1), abs(y1)) <= 1.5:
        x0, y0, x1, y1 = x0 * width, y0 * height, x1 * width, y1 * height
    return [round(float(x0), 4), round(float(y0), 4), round(float(x1), 4), round(float(y1), 4)]


def _build_image_question_regions(
    marks: List[dict],
    issues: List[dict],
    image_width: int,
    image_height: int,
) -> List[dict]:
    issue_map = {
        _question_key(issue.get("question_number")): issue
        for issue in issues or []
        if isinstance(issue, dict) and issue.get("question_number") is not None
    }

    regions: List[dict] = []
    # 先统计本批 `marks` 中带明确 `question_number` 的比例
    explicit_qnums = [
        m.get("question_number") for m in _normalize_marks_list(marks)
        if m.get("question_number") is not None
    ]
    # 如果超过一半的 `mark` 缺少 `question_number`，说明模型没有输出题号，
    # 用位置顺序补全时需要跳过已占用的题号，避免与显式题号冲突
    used_qnums = set(int(q) for q in explicit_qnums if str(q).isdigit())
    auto_counter = 1  # 用于自动分配题号，跳过已显式使用的编号

    for index, mark in enumerate(_normalize_marks_list(marks)):
        raw_qnum = mark.get("question_number")
        if raw_qnum is not None:
            question_number = raw_qnum
        else:
            # 跳过已被显式 `mark` 占用的题号，保证不覆盖已知题号
            while auto_counter in used_qnums:
                auto_counter += 1
            question_number = auto_counter
            auto_counter += 1
        key = _question_key(question_number)
        issue = issue_map.get(key, {})
        answer_bbox_px = (
            _bbox_to_px_list(mark.get("answer_bbox_px"), image_width, image_height)
            or _bbox_to_px_list(mark.get("answer_bbox"), image_width, image_height)
            or _bbox_to_px_list(mark.get("bbox"), image_width, image_height)
            or _bbox_to_px_list(issue.get("answer_bbox_px"), image_width, image_height)
            or _bbox_to_px_list(issue.get("bbox"), image_width, image_height)
        )
        regions.append(
            {
                **dict(mark),
                "question_id": mark.get("question_id") or f"q-{question_number}",
                "question_number": question_number,
                "page_index": int(mark.get("page_index", 0) or 0),
                "question_bbox_px": _bbox_to_px_list(mark.get("question_bbox_px"), image_width, image_height) or answer_bbox_px,
                "answer_bbox_px": answer_bbox_px,
                "question_text_ocr": mark.get("question_text_ocr") or issue.get("question_text_ocr"),
                "answer_text_ocr": mark.get("answer_text_ocr") or mark.get("student_answer") or issue.get("answer_text_ocr"),
                "formula_latex": mark.get("formula_latex") or issue.get("formula_latex"),
                "layout_confidence": round(float(mark.get("layout_confidence", mark.get("confidence", 0.88)) or 0.88), 4),
                "grading_confidence": round(float(mark.get("grading_confidence", mark.get("confidence", 0.86)) or 0.86), 4),
                "anchor_confidence": 0.92 if answer_bbox_px else 0.0,
                "reason": mark.get("reason") or issue.get("description") or issue.get("reason") or "",
                "suggestion": mark.get("suggestion") or issue.get("suggestion") or "",
                "score": mark.get("score", 1 if mark.get("correct") is True else 0),
            }
        )
    return regions


def _question_number_from_region(region: dict) -> int:
    question_number = region.get("question_number")
    if question_number is not None:
        try:
            return int(question_number)
        except (TypeError, ValueError):
            pass
    question_id = str(region.get("question_id") or "q-1")
    digits = "".join(ch for ch in question_id if ch.isdigit())
    return int(digits or 1)


# Qwen/Kimi 包装层，根据配置决定实际使用的模型
async def _grade_document_question(question_region: dict, course: str) -> dict:
    """根据 `USE_QWEN` 环境变量在 Qwen 与 Kimi 之间切换。"""
    use_qwen = os.environ.get("USE_QWEN", "false").lower() == "true"

    if use_qwen and QWEN_ADAPTER_AVAILABLE:
        # 使用 Qwen 模型
        qwen_client = QwenClient()
        return await grade_question_with_qwen(question_region, course, qwen_client)
    else:
        # 回退到 Kimi 模型
        return await _grade_document_question_with_kimi(question_region, course)


async def _grade_document_question_with_kimi(question_region: dict, course: str) -> dict:
    from common.integration.kimi import kimi_client

    question_number = _question_number_from_region(question_region)
    prompt = (
        f"课程：{course or '通用'}\n"
        f"题号：{question_number}\n"
        f"题目：{question_region.get('question_text_ocr') or ''}\n"
        f"学生答案：{question_region.get('answer_text_ocr') or ''}\n"
        f"公式：{question_region.get('formula_latex') or ''}\n\n"
        "请只返回一个 JSON 对象，不要输出 Markdown。\n"
        "格式："
        '{"correct":true,"score":1.0,"reason":"...","suggestion":"...","confidence":0.9}'
    )
    try:
        result = await asyncio.wait_for(
            kimi_client.chat(
                messages=[
                    {
                        "role": "system",
                        "content": "你是严格的作业批改助手。你只评审当前这一个题块，禁止泛化到整卷。",
                    },
                    {"role": "user", "content": prompt},
                ],
                model=settings.KIMI_MODEL,
                temperature=0.1,
                max_tokens=1024,
            ),
            timeout=300.0,  # 单题最多等 5 分钟
        )
    except asyncio.TimeoutError:
        return {
            **question_region,
            "correct": None,
            "score": 0.0,
            "reason": "Kimi 单题批改超时（5min），跳过本题",
            "suggestion": "请人工复核该题。",
            "grading_confidence": 0.0,
            "decision_source": "kimi_question_timeout",
        }

    if "choices" not in result or not result["choices"]:
        return {
            **question_region,
            "correct": None,
            "score": 0.0,
            "reason": result.get("error", "Kimi question review failed"),
            "suggestion": "请人工复核该题。",
            "grading_confidence": 0.0,
            "decision_source": "kimi_question_error",
        }

    raw_content = result["choices"][0]["message"]["content"]
    parsed = _parse_kimi_json_content(raw_content) or {}
    confidence = parsed.get("confidence", parsed.get("grading_confidence", 0.82))
    try:
        confidence = round(float(confidence), 4)
    except (TypeError, ValueError):
        confidence = 0.82

    return {
        **question_region,
        "correct": _normalize_correct_flag(parsed.get("correct")),
        "score": parsed.get("score", 1.0 if _normalize_correct_flag(parsed.get("correct")) else 0.0),
        "reason": parsed.get("reason") or parsed.get("analysis") or "",
        "suggestion": parsed.get("suggestion") or "请根据批注修正答案。",
        "grading_confidence": confidence,
        "anchor_confidence": 0.9 if question_region.get("answer_bbox_px") else 0.0,
        "decision_source": "kimi_question_review",
        "kimi_verdict": "document_question_reviewed",
    }


def _issue_from_question_result(question_result: dict) -> dict:
    return {
        "question_id": question_result.get("question_id"),
        "question_number": question_result.get("question_number"),
        "page": question_result.get("page_index", 0),
        "page_index": question_result.get("page_index", 0),
        "type": "review_issue",
        "severity": "medium" if question_result.get("correct") is False else "info",
        "reason": question_result.get("reason") or "请复核该题。",
        "description": question_result.get("reason") or "请复核该题。",
        "suggestion": question_result.get("suggestion") or "请根据批注修正答案。",
        "bbox": question_result.get("answer_bbox_px") or question_result.get("question_bbox_px"),
        "question_bbox_px": question_result.get("question_bbox_px"),
        "answer_bbox_px": question_result.get("answer_bbox_px"),
        "question_text_ocr": question_result.get("question_text_ocr"),
        "answer_text_ocr": question_result.get("answer_text_ocr"),
        "formula_latex": question_result.get("formula_latex"),
        "decision_source": question_result.get("decision_source"),
        "grading_confidence": question_result.get("grading_confidence"),
        "correct": question_result.get("correct"),
    }


def _build_pdf_preview_payload(question_result: dict) -> dict:
    answer_bbox = question_result.get("answer_bbox_px")
    question_bbox = question_result.get("question_bbox_px")
    anchor_bbox = answer_bbox or question_bbox
    if isinstance(anchor_bbox, list) and len(anchor_bbox) >= 4:
        annotation_anchor_px = [
            round(float(anchor_bbox[2] + 18), 4),
            round(float(anchor_bbox[1]), 4),
            round(float(anchor_bbox[2] + 118), 4),
            round(float(anchor_bbox[1] + max(42.0, anchor_bbox[3] - anchor_bbox[1])), 4),
        ]
    else:
        annotation_anchor_px = None

    return {
        "question_id": question_result.get("question_id"),
        "page_index": question_result.get("page_index", 0),
        "question_bbox_px": question_result.get("question_bbox_px"),
        "answer_bbox_px": question_result.get("answer_bbox_px"),
        "annotation_anchor_px": annotation_anchor_px,
        "body": f"{question_result.get('reason') or ''} {question_result.get('suggestion') or ''}".strip(),
    }


def _is_source_code_file(filename: str, mime_type: Optional[str] = None) -> bool:
    ext = (os.path.splitext(filename or "")[1] or "").lower()
    if ext in {".java", ".py", ".js", ".ts", ".cpp", ".c", ".cs", ".go", ".kt"}:
        return True
    normalized_mime = (mime_type or "").lower()
    return normalized_mime.startswith("text/")


def _normalize_review_score(score: object, total_score: object) -> tuple[float, float]:
    try:
        score_value = float(score)
    except (TypeError, ValueError):
        score_value = 0.0
    try:
        total_value = float(total_score)
    except (TypeError, ValueError):
        total_value = 100.0

    if total_value <= 10.0:
        return round(score_value / max(total_value, 1.0) * 100.0, 2), 100.0
    if total_value and total_value != 100.0:
        return round(score_value / total_value * 100.0, 2), 100.0
    return round(score_value, 2), round(total_value or 100.0, 2)


def _read_source_code_text(content: bytes) -> str:
    for encoding in ("utf-8", "utf-8-sig", "gb18030", "gbk", "latin-1"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="replace")


def _build_code_source_docx_bytes(code_text: str, title: str, context_excerpt: str = "") -> bytes:
    from docx import Document
    from docx.shared import Pt

    document = Document()
    document.core_properties.title = title
    style = document.styles["Normal"]
    style.font.name = "Consolas"
    style.font.size = Pt(10)
    document.add_heading(title, level=1)
    if context_excerpt.strip():
        document.add_paragraph("作业上下文摘录：")
        document.add_paragraph(context_excerpt[:1000])
    document.add_paragraph("Source code:")
    for line_no, line in enumerate(code_text.splitlines(), start=1):
        document.add_paragraph(f"{line_no:03d}: {line}")
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _build_text_source_docx_bytes(title: str, body_text: str, context_excerpt: str = "") -> bytes:
    from docx import Document

    document = Document()
    # 使用固定标题，避免原文件名因编码异常导致文档标题乱码
    safe_title = "学生作业文档"
    document.core_properties.title = safe_title
    document.add_heading(safe_title, level=1)
    if context_excerpt.strip():
        document.add_paragraph("Assignment context excerpt:")
        document.add_paragraph(context_excerpt[:1000])
    for paragraph in (body_text or "").splitlines():
        paragraph = paragraph.strip()
        if paragraph:
            document.add_paragraph(paragraph)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _docx_has_main_document(content: bytes) -> bool:
    if not zipfile.is_zipfile(io.BytesIO(content)):
        return False
    try:
        with zipfile.ZipFile(io.BytesIO(content), "r") as zf:
            return "word/document.xml" in zf.namelist()
    except Exception:
        return False


def _find_code_anchor_snippet(code_text: str, hint_text: str) -> str:
    if not hint_text.strip():
        return ""
    lines = code_text.splitlines()
    identifiers = re.findall(r"[A-Za-z_]\w*(?:\(\))?", hint_text)
    prioritized = []
    for identifier in identifiers:
        name = identifier.replace("()", "")
        if name not in prioritized:
            prioritized.append(name)
    for name in prioritized:
        for index, line in enumerate(lines):
            if name in line:
                snippet = "\n".join(lines[index:index + 5]).strip()
                if snippet:
                    return snippet
    return ""


def _find_text_anchor_snippet(source_text: str, hint_text: str) -> str:
    if not hint_text.strip():
        return ""
    lines = [line.strip() for line in source_text.splitlines() if line.strip()]

    quoted = re.findall(r'"([^"]+)"|`([^`]+)`|“([^”]+)”', hint_text)
    quoted_tokens = [token for triple in quoted for token in triple if token]
    formulas = re.findall(r'=[A-Z]+\([^)\n]+\)', hint_text)
    cell_refs = re.findall(r'\b[A-Z]+\d+(?::[A-Z]+\d+)?\b', hint_text)
    step_refs = re.findall(r'\bStep\s+\d+\b|第[一二三四五六七八九十\d]+[步题项]', hint_text, re.IGNORECASE)
    keyword_tokens = re.findall(r"[A-Za-z_]\w+|[\u4e00-\u9fff]{2,}", hint_text)

    candidates = []
    candidates.extend(quoted_tokens)
    candidates.extend(formulas)
    candidates.extend(cell_refs)
    candidates.extend(step_refs)
    candidates.extend(keyword_tokens)

    def _score_line(line: str) -> int:
        score = 0
        lowered_line = line.lower()
        for candidate in candidates:
            if not candidate:
                continue
            raw = candidate.strip()
            if not raw:
                continue
            if raw in line:
                score += 100 if raw in quoted_tokens else 45
            elif raw.lower() in lowered_line:
                score += 25
        return score

    scored_lines = [(line, _score_line(line)) for line in lines]
    scored_lines = [item for item in scored_lines if item[1] > 0]
    if scored_lines:
        scored_lines.sort(key=lambda item: item[1], reverse=True)
        return scored_lines[0][0]

    for candidate in candidates:
        lowered = candidate.lower()
        for line in lines:
            if lowered in line.lower():
                return line
    return ""


def _focus_reasoning_issue_section(reasoning_text: str) -> str:
    text = (reasoning_text or "").strip()
    if not text:
        return ""
    markers = [
        "Issues found:",
        "Issues I can identify:",
        "Potential issues:",
        "Issues:",
        "Major issues:",
    ]
    lower_text = text.lower()
    for marker in markers:
        index = lower_text.find(marker.lower())
        if index != -1:
            return text[index + len(marker):].strip()
    return text


def _derive_kimi_issues_from_reasoning(reasoning_text: str, code_text: str = "") -> List[dict]:
    text = _focus_reasoning_issue_section(reasoning_text)
    if not text:
        return []

    parts = re.split(r"\n\s*(?=\d+\.\s+)", text)
    issues: List[dict] = []
    for part in parts:
        stripped = part.strip()
        if not re.match(r"^\d+\.\s+", stripped):
            continue
        body = re.sub(r"^\d+\.\s+", "", stripped).strip()
        sentence = re.split(r"(?<=[.!?])\s+", body, maxsplit=1)[0].strip()
        location_match = re.search(r"(?:in|at)\s+the\s+`?([A-Za-z_]\w*(?:\(\))?)`?", body, re.IGNORECASE)
        line_match = re.search(r"line\s+(\d+)", body, re.IGNORECASE)
        location = location_match.group(1) if location_match else ""
        if line_match:
            location = f"{location} line {line_match.group(1)}".strip()
        severity = "medium"
        lower_body = body.lower()
        if any(token in lower_body for token in ("critical", "severe", "unsafe", "race condition")):
            severity = "high"
        elif any(token in lower_body for token in ("minor", "small", "low risk")):
            severity = "low"
        anchor_snippet = _find_code_anchor_snippet(code_text, body)
        issues.append(
            {
                "description": sentence or body[:240],
                "severity": severity,
                "location": location or "Code review",
                "anchor_snippet": anchor_snippet,
                "suggestion": "Review and refine this implementation detail.",
            }
        )
    return issues[:8]


def _derive_document_issues_from_reasoning(reasoning_text: str, source_text: str = "") -> List[dict]:
    text = _focus_reasoning_issue_section(reasoning_text)
    if not text:
        return []

    parts = re.split(r"\n\s*(?=\d+\.\s+)", text)
    issues: List[dict] = []
    for part in parts:
        stripped = part.strip()
        if not re.match(r"^\d+\.\s+", stripped):
            continue
        body = re.sub(r"^\d+\.\s+", "", stripped).strip()
        body = re.sub(r"^\*+|\*+$", "", body).strip()
        sentence = re.split(r"(?<=[.!?])\s+", body, maxsplit=1)[0].strip()
        location_match = re.search(r"(?:in|at)\s+the\s+([A-Za-z_][\w\s.-]+)", body, re.IGNORECASE)
        location = location_match.group(1).strip() if location_match else "Document section"
        anchor_snippet = _find_text_anchor_snippet(source_text, body)
        if anchor_snippet:
            if "高级筛选" in anchor_snippet or "I1:J5" in anchor_snippet:
                location = "高级筛选"
            elif "=SUM(" in anchor_snippet or "=AVERAGE(" in anchor_snippet:
                location = "数组公式"
            elif "2/3" in anchor_snippet or "B50" in anchor_snippet:
                location = "单元格数据录入"
        severity = "medium"
        lower_body = body.lower()
        if any(token in lower_body for token in ("critical", "severe", "malformed")):
            severity = "high"
        elif any(token in lower_body for token in ("minor", "small", "low")):
            severity = "low"
        issues.append(
            {
                "description": sentence or body[:240],
                "severity": severity,
                "location": location,
                "anchor_snippet": anchor_snippet,
                "suggestion": "请仔细检查并修正该部分内容。",
            }
        )
    return issues[:12]


async def _review_java_code_with_kimi(code_text: str, course: str, assignment_excerpt: str = "") -> dict:
    from common.integration.kimi import KimiClient, kimi_client

    trimmed_excerpt = (assignment_excerpt or "").strip()[:1500]

    # 从 RAG 加载参考代码，仅在 Java 课程下启用，避免 `course` 为空时误用 Java 参考库
    _java_course = course if course and ("java" in (course or "").lower() or "对象" in (course or "") or "oop" in (course or "").lower()) else "面向对象程序设计（Java）"
    rag_targets = _resolve_assignment_rag_targets(_java_course, "")
    reference_code = await _load_assignment_reference_text_from_rag(rag_targets)
    reference_section = ""
    if reference_code and reference_code.strip():
        reference_section = f"\n\n【参考正确实现】\n{reference_code.strip()[:3000]}\n"

    user_prompt = (
        f"课程：{course or '面向对象程序设计（Java）'}\n"
        f"题目要求摘录：\n{trimmed_excerpt}\n"
        f"{reference_section}\n"
        "请批改以下学生提交的 Java 代码，返回一个 JSON 对象，包含字段：score、total_score、summary、issues。\n"
        "严格对照题目要求和上方参考实现，逐类逐方法检查以下所有维度，每个问题单独一条 issue，不得合并或遗漏：\n\n"
        "【类结构】\n"
        "  ① Spaceship 是否声明为 abstract class\n"
        "  ② CargoShuttle 是否 extends Spaceship\n"
        "  ③ ExplorerProbe 是否 extends Spaceship\n\n"
        "【字段声明】\n"
        "  ④ Spaceship.fuel 是否声明为 private final double\n"
        "  ⑤ EngineConfig.engineID 是否声明为 private\n"
        "  ⑥ Spaceship.totalInstances 是否声明为 private static int\n\n"
        "【构造方法】\n"
        "  ⑦ EngineConfig 构造方法：是否用 this.engineID = engineID（而非 engineID = engineID 自赋值）\n"
        "  ⑧ Spaceship 构造方法：末尾是否有 totalInstances++\n"
        "  ⑨ CargoShuttle 构造方法：是否用 super(fuel, engineID) 而非直接调用 Spaceship(...)\n"
        "  ⑩ ExplorerProbe 构造方法：是否先执行 this.scientificInstruments = new ArrayList<>() 再 add\n\n"
        "【方法实现】\n"
        "  ⑪ getTotalInstances()：是否为 static，且不使用 this.totalInstances\n"
        "  ⑫ Spaceship.clone()：是否 cloned.engine = this.engine.clone() 深拷贝，且有 totalInstances++\n"
        "  ⑬ CargoShuttle.clone()：返回是否强转为 (CargoShuttle)，且 cargoCapacity 是否拷贝\n"
        "  ⑭ ExplorerProbe.clone()：是否 cloned.scientificInstruments = new ArrayList<>(this.scientificInstruments)\n"
        "  ⑮ CargoShuttle.loadCargo()：方法体是否非空，是否执行 this.cargoCapacity += amount\n"
        "  ⑯ toString()：是否有完整方法体（非空声明），字符串拼接格式是否正确\n"
        "  ⑰ ExplorerProbe.addInstrument()：是否调用 this.scientificInstruments.add(instrument)\n\n"
        "【main 方法】\n"
        "  ⑱ 创建对象是否用 new 关键字\n"
        "  ⑲ 强制转型是否正确：如 ((CargoShuttle) fleet.get(2)).loadCargo(...)\n"
        "  ⑳ Collections.sort 是否提供 Comparator 或 Spaceship 实现 Comparable\n\n"
        "每条 issue 必须包含：\n"
        "  description（中文错误描述）、\n"
        "  severity（error/warning/info）、\n"
        "  location（类名.方法名，如 'EngineConfig 构造方法'、'Spaceship.clone()'）、\n"
        "  anchor_snippet（从代码原文中逐字截取的 10-80 字连续代码片段）、\n"
        "  suggestion（中文改进建议，包含正确写法代码示例）。\n"
        "所有文字使用中文（代码片段除外）。\n\n"
        f"学生代码：\n{code_text}"
    )
    result = await kimi_client.chat(
        messages=[
            {"role": "system", "content": "你是严格而公正的Java课程批改助手，只使用中文回答，只返回 JSON。"},
            {"role": "user", "content": user_prompt},
        ],
        model="kimi-k2.5",
        max_tokens=3000,
        response_format={"type": "json_object"},
    )
    content = KimiClient.extract_message_text(result)
    parsed = _parse_kimi_json_content(content) or {
        "score": None,
        "total_score": 100,
        "summary": content[:500],
        "issues": [],
    }
    if not parsed.get("issues"):
        message = (result.get("choices") or [{}])[0].get("message", {}) if isinstance(result, dict) else {}
        parsed["issues"] = _derive_kimi_issues_from_reasoning(message.get("reasoning_content", ""), code_text)
        if not parsed.get("summary"):
            parsed["summary"] = (message.get("reasoning_content", "") or content)[:500]
    score, total_score = _normalize_review_score(parsed.get("score"), parsed.get("total_score"))
    return {
        **parsed,
        "score": score if parsed.get("score") is not None else None,
        "total_score": total_score,
        "raw_result": result,
    }
    content = KimiClient.extract_message_text(result)
    parsed = _parse_kimi_json_content(content) or {
        "score": None,
        "total_score": 100,
        "summary": content[:500],
        "issues": [],
    }
    if not parsed.get("issues"):
        message = (result.get("choices") or [{}])[0].get("message", {}) if isinstance(result, dict) else {}
        parsed["issues"] = _derive_kimi_issues_from_reasoning(message.get("reasoning_content", ""), code_text)
        if not parsed.get("summary"):
            parsed["summary"] = (message.get("reasoning_content", "") or content)[:500]
    score, total_score = _normalize_review_score(parsed.get("score"), parsed.get("total_score"))
    return {
        **parsed,
        "score": score if parsed.get("score") is not None else None,
        "total_score": total_score,
        "raw_result": result,
    }


def _looks_like_source_code(text: str) -> bool:
    """启发式判断文本更像源码而不是普通文档。"""
    if not text:
        return False
    sample = text[:3000]
    # 判定 Java 或源码文本的强特征
    code_patterns = [
        r'\bclass\s+\w+',                        # 类定义，支持带或不带访问修饰符
        r'\bpublic\s+class\b',
        r'\b(?:private|protected|public)\s+\w+\s+\w+\s*[=;({]',
        r'\bvoid\s+\w+\s*\(',
        r'\bstatic\s+\w',
        r'\bnew\s+[A-Z]\w+\(',
        r'@Override',
        r'\bSystem\.out\.print',
        r'\bimport\s+java\.',
        r'\bextends\s+\w+',
        r'\bimplements\s+\w+',
        r'\bthrows\s+\w+',
    ]
    import re as _re
    hits = sum(1 for p in code_patterns if _re.search(p, sample))
    return hits >= 2


async def _review_text_document_with_kimi(document_text: str, course: str, assignment_text: str = "") -> dict:
    from common.integration.kimi import KimiClient, kimi_client

    # 截断策略：代码文件放宽到 12000 字，实验报告限制为 8000 字
    # 先做 `is_code` 检测，因此这里需要完整文本
    is_code = _looks_like_source_code(document_text)
    CHAR_LIMIT = 12000 if is_code else 8000
    truncated = len(document_text) > CHAR_LIMIT
    doc_excerpt = document_text[:CHAR_LIMIT]
    if truncated:
        import logging
        logging.getLogger(__name__).warning(
            "Document truncated for Kimi review: %d → %d chars (course=%s)",
            len(document_text), CHAR_LIMIT, course,
        )

    # 题目要求片段（截取前 3000 字，避免超长）
    # 同时做质量检测：如果中文字符比例 < 10%，说明是 OCR 乱码，丢弃
    assignment_section = ""
    if assignment_text and assignment_text.strip():
        trimmed_assignment = assignment_text.strip()[:3000]
        chinese_chars = sum(1 for c in trimmed_assignment if '\u4e00' <= c <= '\u9fff')
        chinese_ratio = chinese_chars / max(len(trimmed_assignment), 1)
        if chinese_ratio >= 0.1:  # 至少 10% 是中文才视为有效
            assignment_section = f"【题目要求/评分标准】\n{trimmed_assignment}\n\n"
        else:
            import logging
            logging.getLogger(__name__).warning(
                "Assignment text looks like garbage (chinese_ratio=%.2f), skipping", chinese_ratio
            )

    # 代码作业：从 RAG 加载参考实现，例如 `SpaceControlCenter.java`
    reference_code_section = ""
    if is_code:
        try:
            rag_targets = _resolve_assignment_rag_targets(course or "", "")
            reference_code = await _load_assignment_reference_text_from_rag(rag_targets)
            if reference_code and reference_code.strip():
                reference_code_section = f"【参考正确实现】\n{reference_code.strip()[:3000]}\n\n"
        except Exception:
            pass

    if is_code:
        # ── 代码作业专用提示词（含参考实现对比）────────────────────────────
        prompt = (
            f"课程：{course or '通用'}\n"
            f"{assignment_section}"
            f"{reference_code_section}"
            "请批改以下学生提交的 Java 源代码作业，返回一个 JSON 对象，包含字段：score、total_score、summary、issues。\n"
            "严格对照题目要求和上方参考实现，逐类逐方法检查所有维度，每个问题单独一条 issue：\n"
            "  【类结构】abstract 修饰符、extends/implements 关系是否正确\n"
            "  【字段】访问修饰符(private/public)、final/static 是否正确\n"
            "  【构造方法】this. 赋值、super() 调用、totalInstances++ 是否存在\n"
            "  【clone()】是否对所有引用字段深拷贝、返回类型是否强转、是否有 totalInstances++\n"
            "  【方法体】loadCargo/addInstrument 等方法体是否非空且逻辑正确\n"
            "  【toString()】是否有完整方法体和正确字符串拼接\n"
            "  【静态方法】是否误用 this 访问静态字段\n"
            "  【main方法】new 关键字、强制转型、Collections.sort 的 Comparator\n"
            "每条 issue 必须包含：description（中文）、severity（error/warning/info）、"
            "location（类名.方法名）、anchor_snippet（代码原文片段10-80字）、suggestion（中文含正确代码示例）。\n"
            "所有文字使用中文（代码片段除外）。\n\n"
            f"代码{' （已截断）' if truncated else ''}：\n{doc_excerpt}"
        )
    else:
        # ── 实验报告/文档专用提示词 ───────────────────────────────────────────
        prompt = (
            f"课程：{course or '通用'}\n"
            f"{assignment_section}"
            "请批改以下学生实验报告，返回一个 JSON 对象，包含字段：score、total_score、summary、issues。\n"
            "严格对照题目要求，按以下维度逐条检查，每个问题单独一条 issue，理想 10-20 条：\n\n"
            "【操作步骤正确性】\n"
            "  - 公式/函数是否正确：阈值数值（如条件格式应为>80而非>60）、函数名称（如应用RANK.EQ而非RANK）\n"
            "  - 操作步骤是否完整：如录入分数前是否设置单元格格式为分数格式\n"
            "  - 数组公式确认方式：普通公式不能称为数组公式，数组公式需Ctrl+Shift+Enter\n"
            "  - 区域引用是否正确：高级筛选条件区域应横向排列（同行为AND关系），不能纵向堆叠\n"
            "  - 分数段区间是否与题目一致\n\n"
            "【内容方向正确性】\n"
            "  - 四、实验数据分析及结论：该节应写实验结果分析与心得，不得将操作步骤或注意事项复制进来\n"
            "  - 实验仪器：只需写关键硬件（CPU型号、内存大小），不需要列举散热器、电源、主板等配件\n"
            "  - 数据分析段引用的公式/函数名称应与步骤段保持一致且正确\n\n"
            "【严格禁止以下行为】\n"
            "1. 不得批改姓名/学号/班级格式/实验日期等个人信息类问题。\n"
            "2. 列引用必须依据【题目要求/评分标准】中提供的列结构，若未提供则不得自行假设具体列字母。\n"
            "3. 不得批评实验原理/实验内容章节的详细程度，只检查该章节是否存在。\n"
            "4. 不得批评思考题是否逐字抄写题目原文。\n"
            "5. 同一操作步骤最多2条批注，不得对同一段文字重复超过2条。\n\n"
            "每条 issue 必须包含：description（错误描述）、severity（error/warning/info）、"
            "location（文档小节标题短语，如 '1. 条件格式设置'、'四、实验数据分析及结论'）、"
            "anchor_snippet（从包含该问题的具体句子中逐字截取的 10-60 字片段）、"
            "suggestion（改进建议，包含正确写法）。\n"
            "所有字段内容必须使用中文。\n\n"
            f"文档{' （已截断）' if truncated else ''}：\n{doc_excerpt}"
        )
    result = await kimi_client.chat(
        messages=[
            {"role": "system", "content": "你是严格但有建设性的作业批改助手，只使用中文回答，只返回 JSON。"},
            {"role": "user", "content": prompt},
        ],
        model="kimi-k2.5",
        max_tokens=20000,
        response_format={"type": "json_object"},
    )
    content = KimiClient.extract_message_text(result)
    parsed = _parse_kimi_json_content(content) or {
        "score": None,
        "total_score": 100,
        "summary": content[:500],
        "issues": [],
    }
    if not parsed.get("issues"):
        message = (result.get("choices") or [{}])[0].get("message", {}) if isinstance(result, dict) else {}
        reasoning = message.get("reasoning_content", "")
        parsed["summary"] = parsed.get("summary") or reasoning[:500]
        # 不再执行兜底推断，只使用 Kimi 实际返回的批改结果
    score, total_score = _normalize_review_score(parsed.get("score"), parsed.get("total_score"))
    # `score=None` 时按未评分处理，避免前端对 `Number(null)` 的展示产生误导
    # 这里保留 `None`，让前端能区分“未评分”和“得 0 分”
    effective_score = score if parsed.get("score") is not None else None
    return {
        **parsed,
        "score": effective_score,
        "total_score": total_score,
        "raw_result": result,
    }


def _build_unreadable_document_result(filename: str) -> dict:
    issue = {
        "description": f"文件 {filename} 无法自动解析为可批改正文。",
        "severity": "warning",
        "location": "Document parser",
        "anchor_snippet": "",
        "suggestion": "建议转存为标准 .docx 或提供清晰 PDF/图片后重新批改。",
    }
    return {
        "score": 60.0,
        "total_score": 100.0,
        "summary": f"{filename} 未能自动解析，已生成人工复核提示文档。",
        "issues": [issue],
        "raw_result": None,
    }


async def _ocr_pdf_reference_with_kimi(content: bytes) -> str:
    if not _is_kimi_api_configured():
        return ""
    try:
        import fitz
        from common.integration.kimi import kimi_client

        document = fitz.open(stream=content, filetype="pdf")
        page_texts = []
        pages_to_read = min(2, len(document))
        for page_index in range(pages_to_read):
            page = document[page_index]
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            image_bytes = pix.tobytes("png")
            text = await kimi_client.vision_chat(
                prompt="请对这张作业题目页做 OCR，只输出题目要求正文，不要解释，不要 Markdown。",
                images=[image_bytes],
                model="kimi-k2.5",
                max_tokens=3000,
            )
            if text.strip():
                page_texts.append(text.strip())
        document.close()
        return "\n".join(page_texts).strip()
    except Exception:
        return ""


def _infer_course_from_context(filename: str, text: str) -> Optional[str]:
    """从文件名和文档内容推断课程，作为 course 参数缺失时的兜底。"""
    fn = (filename or "").lower()
    t = (text or "")[:2000]
    t_lower = t.lower()
    if "excel" in fn or "导论" in fn or "实验报告" in fn or ("excel" in t_lower and "高级筛选" in t):
        return "计算机科学与技术专业导论"
    if "java" in fn or "oop" in fn or "对象与类" in fn or "class spaceship" in t_lower or "public class" in t_lower:
        return "面向对象程序设计（Java）"
    return None


def _looks_like_excel_experiment_report(filename: str, course: str, document_text: str) -> bool:
    lowered_name = (filename or "").lower()
    lowered_course = (course or "").lower()
    text = document_text or ""
    # 文件名匹配（最可靠）
    by_filename = (
        "excel" in lowered_name
        or "实验报告" in lowered_name
        or ("导论" in lowered_name and "报告" in lowered_name)
    )
    # 课程名匹配
    by_course = (
        "excel" in lowered_course
        or "导论" in (course or "")
        or "computer_science_intro" in lowered_course
    )
    # 内容匹配（兜底）
    by_content = "实验报告" in text and "数组公式" in text and "高级筛选" in text
    return by_filename or by_course or by_content


def _resolve_assignment_rag_targets(course: str, filename: str) -> List[dict]:
    lowered_course = (course or "").lower()
    lowered_name = (filename or "").lower()
    raw_course = course or ""

    is_excel = (
        "excel" in lowered_course
        or "excel" in lowered_name
        or "导论" in raw_course
    )
    is_java = (
        "java" in lowered_course
        or "java" in lowered_name
        or "对象与类" in raw_course
        or "spacecontrolcenter" in lowered_name
    )

    if is_excel:
        return [
            {
                "course_id": "computer_science_intro_assignment",
                "filename_keywords": ["excel", "assignment"],
            },
            {
                "course_id": "computer_science_intro_material",
                "filename_keywords": ["excel", "material"],
            },
        ]

    if is_java:
        return [
            {
                "course_id": "java_oop_assignment",
                "filename_keywords": ["java", "assignment"],
            }
        ]

    return []


async def _load_assignment_reference_text_from_rag(targets: List[dict]) -> str:
    if not targets:
        return ""

    try:
        from sqlalchemy import select
        from services.knowledge.rag.main import RAGDocument
    except Exception:
        return ""

    collected_parts: List[str] = []
    seen = set()

    try:
        async with AsyncSessionLocal() as session:
            for target in targets:
                result = await session.execute(
                    select(RAGDocument).where(RAGDocument.course_id == target["course_id"])
                )
                rows = result.scalars().all()
                keywords = [str(item).lower() for item in target.get("filename_keywords", []) if item]
                matched_rows = []
                fallback_rows = []
                for row in rows:
                    metadata = getattr(row, "doc_metadata", {}) or {}
                    stored_filename = str(metadata.get("filename") or "").lower()
                    if keywords and all(keyword in stored_filename for keyword in keywords):
                        matched_rows.append(row)
                    else:
                        fallback_rows.append(row)
                candidate_rows = matched_rows or fallback_rows
                for row in candidate_rows:
                    metadata = getattr(row, "doc_metadata", {}) or {}
                    stored_filename = str(metadata.get("filename") or "").lower()
                    content = str(getattr(row, "content", "") or "").strip()
                    if not content:
                        continue
                    dedupe_key = (target["course_id"], stored_filename, content)
                    if dedupe_key in seen:
                        continue
                    seen.add(dedupe_key)
                    collected_parts.append(content)
    except Exception:
        return ""

    return "\n\n".join(collected_parts).strip()


async def _load_assignment_reference_text(course: str, filename: str) -> str:
    repo_root = Path(__file__).resolve().parents[4]
    cache_dir = repo_root / "output" / "reference_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    candidate_files: List[Path] = []
    lowered_course = (course or "").lower()
    lowered_name = (filename or "").lower()
    rag_targets = _resolve_assignment_rag_targets(course, filename)

    rag_text = await _load_assignment_reference_text_from_rag(rag_targets)
    if rag_text:
        return rag_text

    search_dirs = [
        repo_root / "output" / "case_batch_inputs",
        repo_root / "output" / "case_batch_input_ascii",
        repo_root / "output",
    ]
    for base in search_dirs:
        if not base.exists():
            continue
        if "excel" in lowered_course or "excel" in lowered_name or "导论" in course:
            candidate_files.extend(sorted(base.glob("*excel*assignment*.pdf")))
            candidate_files.extend(sorted(base.glob("*assignment*.pdf")))
        if "java" in lowered_course or "java" in lowered_name:
            candidate_files.extend(sorted(base.glob("*java*assignment*.pdf")))

    seen = set()
    for path in candidate_files:
        if path in seen or not path.is_file():
            continue
        seen.add(path)
        cache_file = cache_dir / f"{path.stem}.txt"
        if cache_file.exists():
            cached = cache_file.read_text(encoding="utf-8", errors="replace").strip()
            if cached:
                return cached
        try:
            extracted = await extract_pdf_text(path.read_bytes(), str(path))
            if not extracted.strip() and path.suffix.lower() == ".pdf":
                extracted = await _ocr_pdf_reference_with_kimi(path.read_bytes())
            if extracted.strip():
                cache_file.write_text(extracted, encoding="utf-8")
                return extracted
        except Exception:
            continue
    return ""


def _reference_rag_root() -> Path:
    return Path(__file__).resolve().parents[4] / "output" / "reference_rag"


def _load_teacher_reference_records(course: str, filename: str = "") -> List[dict]:
    reference_root = _reference_rag_root()
    lowered_name = (filename or "").lower()
    lowered_course = (course or "").lower()

    # 按文件名/课程名判断用哪个参考文件（最可靠）
    if (
        "excel" in lowered_name
        or "实验报告" in lowered_name
        or "excel" in lowered_course
        or "导论" in (course or "")
        or "computer_science_intro" in lowered_course
    ):
        candidate = reference_root / "computer_science_intro_assignment.json"
        if candidate.exists():
            return load_reference_records(candidate)

    if (
        "java" in lowered_name
        or "对象" in lowered_name
        or "java" in lowered_course
        or "oop" in lowered_course
    ):
        candidate = reference_root / "java_oop_assignment.json"
        if candidate.exists():
            return load_reference_records(candidate)

    # 兜底：按课程标识查找
    target = reference_root / course_reference_filename(course)
    return load_reference_records(target)


def _seed_teacher_reference_records(course: str, docx_path: Path) -> List[dict]:
    records = build_teacher_reference_records_from_docx(docx_path)
    if records:
        reference_root = _reference_rag_root()
        reference_root.mkdir(parents=True, exist_ok=True)
        target = reference_root / course_reference_filename(course)
        save_reference_records(records, target)
    return records


async def _load_homework_review_source(homework_id: str):
    ensure_bucket()
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select

        result = await session.execute(select(Homework).where(Homework.homework_id == homework_id))
        homework_rec = result.scalar_one_or_none()
        if not homework_rec:
            raise HTTPException(status_code=404, detail="作业不存在")

    student_id = homework_rec.student_id
    original_filename = homework_rec.filename
    object_name = f"{student_id}/{homework_id}/{original_filename}"
    file_content = read_homework_local(homework_rec.file_url)
    if file_content is None:
        client = get_minio_client()
        try:
            response = client.get_object(settings.MINIO_BUCKET_HOMEWORK, object_name)
            file_content = response.read()
            response.close()
            response.release_conn()
        except S3Error:
            raise HTTPException(status_code=404, detail="文件不存在于 MinIO 或本地，请确认上传成功")

    return homework_rec, file_content


async def _save_image_review_record(
    *,
    homework_rec,
    homework_id: str,
    original_filename: str,
    graded_png: bytes,
    graded_filename: str,
    marks: List[dict],
    issues: List[dict],
    summary: str,
    score: float,
    total_score: float,
    vision: dict,
):
    student_id = homework_rec.student_id
    used_local_vlm = not vision.get("vision_fallback")
    review_id = f"{'localvlm' if used_local_vlm else 'kimi'}_img_{homework_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    review_object_name = f"{student_id}/{review_id}/{graded_filename}"
    graded_file_url = upload_review_artifact(review_object_name, graded_png, "image/png")
    runtime_status = _build_grading_runtime_status(vision)
    marks_json = json.dumps(marks, ensure_ascii=False)[:5000]

    kimi_raw = ""
    try:
        kr = vision.get("kimi_result") or {}
        kimi_raw = (kr.get("choices", [{}])[0].get("message", {}).get("content", "") or "")[:500]
    except Exception:
        pass

    async with AsyncSessionLocal() as session:
        from sqlalchemy import select, update as sql_update

        existing_result = await session.execute(select(HomeworkReview).where(HomeworkReview.homework_id == homework_id))
        existing = existing_result.scalar_one_or_none()
        review_details_payload = {
            "summary": summary,
            "marks": marks,
            "kimi_raw": kimi_raw,
            "graded_image": graded_file_url,
            "vision_fallback": vision.get("vision_fallback", False),
            "vlm_runtime": vision.get("vlm_runtime"),
            "runtime_status": runtime_status,
            "overlay_preview_url": graded_file_url,
            "primary_grader": vision.get("primary_grader"),
            "auxiliary_grader": vision.get("auxiliary_grader"),
            "kimi_assisted": vision.get("kimi_assisted", False),
            "kimi_assist_mode": vision.get("kimi_assist_mode"),
            "kimi_verdict": vision.get("kimi_verdict"),
            "kimi_confidence": vision.get("kimi_confidence"),
            "kimi_reasoning": vision.get("kimi_reasoning"),
            "agreement_with_local": vision.get("agreement_with_local"),
            "final_decision_source": vision.get("final_decision_source"),
            "kimi_review": vision.get("kimi_review"),
            "local_review": vision.get("local_review"),
            "grading_trace": vision.get("grading_trace"),
        }

        if existing:
            existing.review_id = review_id
            existing.original_filename = original_filename
            existing.graded_filename = graded_filename
            existing.graded_file_url = graded_file_url
            existing.file_size = len(graded_png)
            existing.score = score
            existing.total_score = total_score
            existing.status = "completed"
            existing.course = homework_rec.course
            existing.issue_count = len(issues)
            existing.issues_json = json.dumps(issues, ensure_ascii=False)
            existing.code_issues = issues
            existing.grading_model = (
                "hybrid-local-kimi-image"
                if vision.get("kimi_assisted")
                else ("local-vlm-image" if not vision.get("vision_fallback") else "kimi-vision-image")
            )
            existing.grading_time = datetime.utcnow()
            existing.original_content = marks_json
            existing.review_details = review_details_payload
            existing.updated_at = datetime.utcnow()
            review_rec = existing
        else:
            review_rec = HomeworkReview(
                review_id=review_id,
                homework_id=homework_id,
                student_id=student_id,
                original_filename=original_filename,
                graded_filename=graded_filename,
                graded_file_url=graded_file_url,
                file_size=len(graded_png),
                score=score,
                total_score=total_score,
                status="completed",
                course=homework_rec.course,
                issue_count=len(issues),
                issues_json=json.dumps(issues, ensure_ascii=False),
                code_issues=issues,
                grading_model=(
                    "hybrid-local-kimi-image"
                    if vision.get("kimi_assisted")
                    else ("local-vlm-image" if not vision.get("vision_fallback") else "kimi-vision-image")
                ),
                grading_time=datetime.utcnow(),
                original_content=marks_json,
                review_details=review_details_payload,
            )
            session.add(review_rec)

        await session.execute(
            sql_update(Homework).where(Homework.homework_id == homework_id).values(
                status="reviewed",
                updated_at=datetime.utcnow(),
            )
        )
        await session.commit()
        await session.refresh(review_rec)
        return review_rec


async def _save_document_review_record(
    *,
    homework_rec,
    homework_id: str,
    original_filename: str,
    graded_content: bytes,
    graded_filename: str,
    score: float,
    total_score: float,
    issues: List[dict],
    code_text: str,
    review_details_payload: dict,
    grading_model: str,
    review_id: Optional[str] = None,
    graded_file_url: Optional[str] = None,
):
    student_id = homework_rec.student_id
    review_id = review_id or f"kimi_review_{homework_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    if graded_file_url is None:
        review_object_name = f"{student_id}/{review_id}/{graded_filename}"
        graded_file_url = upload_review_artifact(
            review_object_name,
            graded_content,
            "application/pdf" if graded_filename.lower().endswith(".pdf") else "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )

    if review_details_payload.get("native_annotation_download_url") is None and review_details_payload.get("burned_overlay_download_url"):
        review_details_payload["burned_overlay_download_url"] = graded_file_url

    async with AsyncSessionLocal() as session:
        from sqlalchemy import select, update as sql_update

        existing_result = await session.execute(select(HomeworkReview).where(HomeworkReview.homework_id == homework_id))
        existing = existing_result.scalar_one_or_none()

        if existing:
            existing.review_id = review_id
            existing.original_filename = original_filename
            existing.graded_filename = graded_filename
            existing.graded_file_url = graded_file_url
            existing.file_size = len(graded_content)
            existing.score = score
            existing.total_score = total_score
            existing.status = "completed"
            existing.course = homework_rec.course
            existing.issue_count = len(issues)
            existing.issues_json = json.dumps(issues, ensure_ascii=False)
            existing.code_issues = issues
            existing.grading_model = grading_model
            existing.grading_time = datetime.utcnow()
            existing.original_content = code_text[:5000]
            existing.review_details = review_details_payload
            existing.updated_at = datetime.utcnow()
            review_rec = existing
        else:
            review_rec = HomeworkReview(
                review_id=review_id,
                homework_id=homework_id,
                student_id=student_id,
                original_filename=original_filename,
                graded_filename=graded_filename,
                graded_file_url=graded_file_url,
                file_size=len(graded_content),
                score=score,
                total_score=total_score,
                status="completed",
                course=homework_rec.course,
                issue_count=len(issues),
                issues_json=json.dumps(issues, ensure_ascii=False),
                code_issues=issues,
                grading_model=grading_model,
                grading_time=datetime.utcnow(),
                original_content=code_text[:5000],
                review_details=review_details_payload,
            )
            session.add(review_rec)

        await session.execute(
            sql_update(Homework).where(Homework.homework_id == homework_id).values(
                status="reviewed",
                updated_at=datetime.utcnow(),
            )
        )
        await session.commit()
        await session.refresh(review_rec)
        return review_rec, graded_file_url


def read_docx_text(content: bytes) -> str:
    """从docx/doc内容中提取文本，支持：
    - .docx (Open XML / ZIP格式)
    - .doc (OLE2 / Microsoft Office 97-2003 格式) - 仅用于文本提取
    """
    import logging
    logger = logging.getLogger(__name__)

    # 检查内容是否为空
    if not content or len(content) < 4:
        logger.error(f"文件内容为空或太短: {len(content) if content else 0} bytes")
        return ""

    # 检查文件格式
    file_header = content[:4].hex()
    logger.info(f"文件头: {file_header}")

    # 方法1：识别 `docx` 格式，ZIP 文件头通常为 `PK`
    if content[:2] == b'PK':
        try:
            from docx import Document
            doc = Document(io.BytesIO(content))
            parts = []
            for p in doc.paragraphs:
                if p.text.strip():
                    parts.append(p.text)
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        if cell.text.strip():
                            parts.append(cell.text)
            text = '\n'.join(parts)
            if text.strip():
                logger.info(f"成功从 docx 提取 {len(text)} 字符")
                return text
        except Exception as e:
            logger.warning(f"python-docx 读取失败: {e}")

        try:
            with zipfile.ZipFile(io.BytesIO(content), 'r') as z:
                if 'word/document.xml' in z.namelist():
                    with z.open('word/document.xml') as f:
                        xml = f.read().decode('utf-8')
                        text = re.sub(r'<[^>]+>', ' ', xml)
                        text = re.sub(r'\s+', '\n', text).strip()
                        logger.info(f"从 XML 提取 {len(text)} 字符")
                        return text
        except Exception as e:
            logger.error(f"ZIP/XML 读取失败: {e}")

    # 方法2：识别 doc 格式（OLE2 复合文档文件头）
    # `d0cf11e0` 是 OLE2 文件签名
    if content[:4] == b'\xd0\xcf\x11\xe0':
        logger.warning("检测到 .doc 格式（旧版 Word 97-2003 格式），尝试提取正文文本")

        text = ""

        # ── 优先调用 `antiword`：完整解析 FIB 与 piece table，并尽量保留原始换行 ──
        # `antiword` 在 Windows 上通常可随 Git for Windows 一并提供，也可单独安装
        if not text:
            import subprocess as _subprocess
            import shutil as _shutil
            antiword_candidates = [
                "antiword",
                r"C:\Program Files\Git\mingw64\bin\antiword.EXE",
                r"C:\Program Files (x86)\Antiword\antiword.exe",
            ]
            antiword_bin = None
            for candidate in antiword_candidates:
                if _shutil.which(candidate) or (candidate.startswith("C:\\") and __import__('os').path.isfile(candidate)):
                    antiword_bin = candidate
                    break
            if antiword_bin:
                try:
                    # 先写入临时文件，再调用 `antiword`；该工具不支持从标准输入读取
                    import tempfile as _tempfile
                    with _tempfile.NamedTemporaryFile(suffix=".doc", delete=False) as tmp:
                        tmp.write(content)
                        tmp_path = tmp.name
                    proc = _subprocess.run(
                        [antiword_bin, "-w", "0", tmp_path],
                        capture_output=True, timeout=30
                    )
                    __import__('os').unlink(tmp_path)
                    raw = proc.stdout.decode('utf-8', errors='replace').strip()
                    if not raw:
                        # `antiword` 某些情况下会返回 `latin-1` 编码文本
                        raw = proc.stdout.decode('latin-1', errors='replace').strip()
                    if len(raw) > 50:
                        text = raw
                        logger.info(f"antiword 成功提取 doc 文本: {len(text)} 字符")
                    else:
                        logger.warning(f"antiword 输出过短({len(raw)})，stderr: {proc.stderr.decode(errors='replace')[:200]}")
                except Exception as e:
                    logger.warning(f"antiword 提取失败: {e}")
            else:
                logger.warning("未找到 antiword，改用 olefile 字节扫描方式提取")

        # ── 回退方案：使用 `olefile` 做字节扫描（`antiword` 不可用或失败时）──
        if not text:
            try:
                import olefile
                ole = olefile.OleFileIO(io.BytesIO(content))
                extracted_lines: list = []
                try:
                    word_stream = ole.openstream('WordDocument')
                    word_data = word_stream.read()
                    current: list = []
                    for i in range(512, len(word_data)):
                        byte = word_data[i]
                        if 32 <= byte <= 126:
                            current.append(chr(byte))
                        elif byte == 9:
                            current.append('    ')
                        elif byte in (10, 13):
                            seg = ''.join(current).strip()
                            if seg:
                                extracted_lines.append(seg)
                            current = []
                        else:
                            if len(current) >= 4:
                                seg = ''.join(current).strip()
                                if seg:
                                    extracted_lines.append(seg)
                            current = []
                    if current:
                        seg = ''.join(current).strip()
                        if seg:
                            extracted_lines.append(seg)
                except Exception as e:
                    logger.warning(f"olefile WordDocument 读取失败: {e}")
                text = '\n'.join(extracted_lines)
            except ImportError:
                logger.warning("olefile 未安装，无法读取 .doc 格式")
            except Exception as e:
                logger.error(f"OLE2/doc 读取失败: {e}")

        text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', text)
        text = re.sub(r'\n{3,}', '\n\n', text).strip()

        logger.info(f"OLE2 提取文本长度: {len(text)}")

        if len(text) > 50:
            logger.info(f"成功从 doc (OLE2) 提取 {len(text)} 字符")
            return f"[DOC_FORMAT]{text}"


    logger.error(f"无法识别文件格式，文件头: {file_header}")
    return ""


def grade_java_code(code_text: str) -> dict:
    """对Java代码作业进行评分，返回评分结果"""
    score = 100.0
    issues_data = []

    # 1. 检查类定义
    required_classes = ["EngineConfig", "Spaceship", "CargoShuttle", "ExplorerProbe"]
    for cls in required_classes:
        if f"class {cls}" not in code_text:
            issues_data.append({
                "type": "missing_class",
                "severity": "error",
                "class": cls,
                "description": f"缺少 {cls} 类定义",
                "score_impact": -15.0,
                "suggestion": f"请定义 class {cls} {{ }}",
                "location": None,
            })
            score -= 15.0

    # 2. 检查 `EngineConfig` 构造函数
    if "class EngineConfig" in code_text:
        ec_pattern = r'public\s+EngineConfig\s*\([^)]*engineID[^)]*\)'
        if not re.search(ec_pattern, code_text):
            issues_data.append({
                "type": "constructor",
                "severity": "error",
                "class": "EngineConfig",
                "description": "EngineConfig 构造函数参数未正确赋值给字段",
                "score_impact": -5.0,
                "suggestion": "请在构造函数中使用 this.engineID = engineID 进行赋值",
                "location": "EngineConfig 构造函数",
            })
            score -= 5.0

        if re.search(r'(?<![\w.])engineID\s*=\s*engineID\s*;', code_text):
            issues_data.append({
                "type": "this_keyword",
                "severity": "error",
                "class": "EngineConfig",
                "description": "构造函数中出现 engineID = engineID 自我赋值错误",
                "score_impact": -5.0,
                "suggestion": "请使用 this.engineID = engineID 以区分参数和字段",
                "location": "EngineConfig 构造函数",
            })
            score -= 5.0

    # 3. 检查 `Spaceship.getTotalInstances`
    if "class Spaceship" in code_text:
        if re.search(r'public\s+static\s+\w+\s+getTotalInstances\s*\(\s*\)', code_text):
            if re.search(r'\bthis\s*\.\s*totalInstances', code_text):
                issues_data.append({
                    "type": "static_this",
                    "severity": "error",
                    "class": "Spaceship",
                    "description": "静态方法中不能使用 this 关键字访问 totalInstances",
                    "score_impact": -5.0,
                    "suggestion": "请使用 Spaceship.totalInstances 或直接使用 totalInstances（静态方法可直接访问静态字段）",
                    "location": "Spaceship.getTotalInstances()",
                })
                score -= 5.0

        if re.search(r'public\s+\w+\s+clone\s*\(\s*\)', code_text):
            if 'cloned.engine' not in code_text and 'this.engine.clone()' not in code_text:
                issues_data.append({
                    "type": "shallow_clone",
                    "severity": "warning",
                    "class": "Spaceship",
                    "description": "Spaceship.clone() 可能存在浅克隆问题，engine对象未被深拷贝",
                    "score_impact": -10.0,
                    "suggestion": "请在clone()中添加 cloned.engine = this.engine.clone() 实现深克隆",
                    "location": "Spaceship.clone()",
                })
                score -= 10.0

    # 4. 检查 `CargoShuttle`
    if "class CargoShuttle" in code_text:
        if re.search(r'Spaceship\s*\([^)]*\)\s*;', code_text):
            issues_data.append({
                "type": "super_call",
                "severity": "error",
                "class": "CargoShuttle",
                "description": "构造函数中直接调用 Spaceship(...) 而非 super(...)",
                "score_impact": -5.0,
                "suggestion": "请使用 super(fuel, engineID); 调用父类构造函数",
                "location": "CargoShuttle 构造函数",
            })
            score -= 5.0

        if re.search(r'public\s+\w+\s+CargoShuttle\s+clone\s*\(\s*\)', code_text):
            if not re.search(r'cloned\s*\.\s*cargoCapacity\s*=', code_text):
                issues_data.append({
                    "type": "clone_field",
                    "severity": "warning",
                    "class": "CargoShuttle",
                    "description": "CargoShuttle.clone() 可能未拷贝 cargoCapacity 字段",
                    "score_impact": -5.0,
                    "suggestion": "请在clone()中添加 cloned.cargoCapacity = this.cargoCapacity",
                    "location": "CargoShuttle.clone()",
                })
                score -= 5.0

        if re.search(r'getFuel\s*\(\s*\)\s*\+\s*getEngine\s*\(\s*\)', code_text):
            issues_data.append({
                "type": "toString_syntax",
                "severity": "error",
                "class": "CargoShuttle",
                "description": "toString() 方法中缺少操作符，可能写成 getFuel() + getEngine()",
                "score_impact": -3.0,
                "suggestion": "请使用 getFuel() + \" \" + getEngine() 或格式化字符串",
                "location": "CargoShuttle.toString()",
            })
            score -= 3.0

    # 5. 检查 `ExplorerProbe`
    if "class ExplorerProbe" in code_text:
        if 'ArrayList<String> scientificInstruments' in code_text:
            if not re.search(r'new\s+ArrayList', code_text) or \
               'this.scientificInstruments = new ArrayList' not in code_text:
                issues_data.append({
                    "type": "null_pointer",
                    "severity": "error",
                    "class": "ExplorerProbe",
                    "description": "scientificInstruments 未在构造函数中初始化，会导致 NullPointerException",
                    "score_impact": -5.0,
                    "suggestion": "请在构造函数中添加 this.scientificInstruments = new ArrayList<>();",
                    "location": "ExplorerProbe 构造函数",
                })
                score -= 5.0

        if re.search(r'(?<![\w.])add\s*\(\s*instrument\s*\)\s*;', code_text):
            issues_data.append({
                "type": "method_call",
                "severity": "error",
                "class": "ExplorerProbe",
                "description": "调用了不存在的 add() 方法",
                "score_impact": -3.0,
                "suggestion": "请使用 this.scientificInstruments.add(instrument);",
                "location": "ExplorerProbe.addInstrument()",
            })
            score -= 3.0

    # 6. 检查 `SpaceControlCenter.main`
    if "class SpaceControlCenter" in code_text:
        if 'Spaceship(' in code_text and 'new Spaceship' not in code_text and 'new CargoShuttle' not in code_text:
            issues_data.append({
                "type": "new_keyword",
                "severity": "error",
                "class": "SpaceControlCenter",
                "description": "创建对象时可能漏掉了 'new' 关键字",
                "score_impact": -5.0,
                "suggestion": "Java中创建对象必须使用 new 关键字，如 new Spaceship(...)",
                "location": "SpaceControlCenter.main()",
            })
            score -= 5.0

        if 'Collections.sort(fleet)' in code_text:
            issues_data.append({
                "type": "comparable",
                "severity": "error",
                "class": "SpaceControlCenter",
                "description": "Spaceship 未实现 Comparable 接口，无法直接使用 Collections.sort() 排序",
                "score_impact": -5.0,
                "suggestion": "请让 Spaceship 实现 Comparable<Spaceship> 接口并重写 compareTo() 方法",
                "location": "SpaceControlCenter.main() - Collections.sort",
            })
            score -= 5.0

    # 7. 检查 `toString()` 方法签名，避免只有声明没有方法体
    tostring_missing = re.findall(r'public\s+String\s+toString\s*\(\s*\)\s*;', code_text)
    if tostring_missing:
        issues_data.append({
            "type": "tostring_body",
            "severity": "error",
            "class": "通用",
            "description": "存在未实现的 toString() 方法（只有声明没有方法体）",
            "score_impact": -3.0,
            "suggestion": "请在 toString() 方法中添加 return 语句，例如：return \"EngineConfig [engineID=\" + engineID + \"]\";",
            "location": "类中的 toString()",
        })
        score -= 3.0

    # 8. 检查 `Spaceship` 是否声明为 `abstract`，题目要求其为抽象类
    if "class Spaceship" in code_text:
        if not re.search(r'\babstract\s+class\s+Spaceship\b', code_text):
            issues_data.append({
                "type": "missing_abstract",
                "severity": "error",
                "class": "Spaceship",
                "description": "Spaceship 类未声明为 abstract，题目要求其为抽象类",
                "score_impact": -5.0,
                "suggestion": "请改为 abstract class Spaceship implements Cloneable { ... }",
                "location": "Spaceship 类声明",
            })
            score -= 5.0

    # 9. 检查 `fuel` 字段是否声明为 `final`，题目要求其不可变
    if "class Spaceship" in code_text:
        if re.search(r'\bprivate\s+double\s+fuel\b', code_text) and \
           not re.search(r'\bprivate\s+final\s+double\s+fuel\b', code_text):
            issues_data.append({
                "type": "missing_final",
                "severity": "warning",
                "class": "Spaceship",
                "description": "fuel 字段未声明为 final，题目要求燃料值不可变",
                "score_impact": -3.0,
                "suggestion": "请将 private double fuel 改为 private final double fuel",
                "location": "Spaceship.fuel 字段",
            })
            score -= 3.0

    # 10. 检查 `Spaceship` 构造函数是否执行 `totalInstances++`
    if "class Spaceship" in code_text:
        spaceship_block_match = re.search(
            r'public\s+Spaceship\s*\([^)]*\)\s*\{([^}]*(?:\{[^}]*\}[^}]*)*)\}',
            code_text
        )
        if spaceship_block_match:
            constructor_body = spaceship_block_match.group(1)
            if 'totalInstances' not in constructor_body:
                issues_data.append({
                    "type": "missing_counter_constructor",
                    "severity": "error",
                    "class": "Spaceship",
                    "description": "Spaceship 构造函数未执行 totalInstances++，导致实例计数失效",
                    "score_impact": -5.0,
                    "suggestion": "在构造函数末尾添加 totalInstances++;",
                    "location": "Spaceship 构造函数",
                })
                score -= 5.0

    # 11. 检查 `Spaceship.clone()` 是否执行 `totalInstances++`
    if "class Spaceship" in code_text:
        clone_match = re.search(
            r'public\s+Spaceship\s+clone\s*\(\s*\)[^{]*\{([^}]*(?:\{[^}]*\}[^}]*)*)\}',
            code_text
        )
        if clone_match:
            clone_body = clone_match.group(1)
            if 'totalInstances' not in clone_body:
                issues_data.append({
                    "type": "missing_counter_clone",
                    "severity": "warning",
                    "class": "Spaceship",
                    "description": "Spaceship.clone() 未执行 totalInstances++，克隆操作不计入总实例数",
                    "score_impact": -3.0,
                    "suggestion": "在 clone() 返回前添加 totalInstances++;",
                    "location": "Spaceship.clone()",
                })
                score -= 3.0

    # 12. 检查 `CargoShuttle` 是否继承 `Spaceship`
    if "class CargoShuttle" in code_text:
        if not re.search(r'\bclass\s+CargoShuttle\s+extends\s+Spaceship\b', code_text):
            issues_data.append({
                "type": "missing_extends",
                "severity": "error",
                "class": "CargoShuttle",
                "description": "CargoShuttle 未继承 Spaceship，缺少 extends Spaceship",
                "score_impact": -10.0,
                "suggestion": "请改为 class CargoShuttle extends Spaceship { ... }",
                "location": "CargoShuttle 类声明",
            })
            score -= 10.0

    # 13. 检查 `CargoShuttle.clone()` 的返回类型是否做了强制转换
    if "class CargoShuttle" in code_text:
        cargo_clone = re.search(
            r'public\s+CargoShuttle\s+clone\s*\(\s*\)[^{]*\{([^}]*(?:\{[^}]*\}[^}]*)*)\}',
            code_text
        )
        if cargo_clone:
            body = cargo_clone.group(1)
            if 'super.clone()' in body and '(CargoShuttle)' not in body:
                issues_data.append({
                    "type": "missing_cast_cargo_clone",
                    "severity": "warning",
                    "class": "CargoShuttle",
                    "description": "CargoShuttle.clone() 调用 super.clone() 但未强制转型为 CargoShuttle，返回类型不匹配",
                    "score_impact": -3.0,
                    "suggestion": "请改为 return (CargoShuttle) super.clone();",
                    "location": "CargoShuttle.clone()",
                })
                score -= 3.0

    # 14. 检查 `CargoShuttle.toString()` 是否误用裸加法而不是字符串拼接
    if "class CargoShuttle" in code_text:
        cargo_tostring = re.search(
            r'class\s+CargoShuttle[\s\S]*?toString\s*\(\s*\)\s*\{([\s\S]*?)\}(?=\s*(?:@|public|private|protected|class|\}))',
            code_text
        )
        if cargo_tostring:
            ts_body = cargo_tostring.group(1)
            # 裸加法：直接 `getFuel() + getEngine()`，没有任何字符串字面量
            if re.search(r'getFuel\s*\(\s*\)\s*\+\s*getEngine\s*\(\s*\)', ts_body) and \
               '"' not in ts_body:
                issues_data.append({
                    "type": "tostring_type_mismatch",
                    "severity": "error",
                    "class": "CargoShuttle",
                    "description": "CargoShuttle.toString() 将 double 和 EngineConfig 对象直接相加，类型不匹配且缺少字符串标签",
                    "score_impact": -5.0,
                    "suggestion": 'return "CargoShuttle [fuel=" + getFuel() + ", engine=" + getEngine() + ", cargoCapacity=" + cargoCapacity + "]";',
                    "location": "CargoShuttle.toString()",
                })
                score -= 5.0

    # 15. 检查 `ExplorerProbe.clone()` 是否深拷贝 `scientificInstruments`
    if "class ExplorerProbe" in code_text:
        probe_clone = re.search(
            r'public\s+ExplorerProbe\s+clone\s*\(\s*\)[^{]*\{([^}]*(?:\{[^}]*\}[^}]*)*)\}',
            code_text
        )
        if probe_clone:
            body = probe_clone.group(1)
            if 'scientificInstruments' not in body and 'new ArrayList' not in body:
                issues_data.append({
                    "type": "shallow_clone_instruments",
                    "severity": "error",
                    "class": "ExplorerProbe",
                    "description": "ExplorerProbe.clone() 未深拷贝 scientificInstruments 列表，克隆对象与原对象共享同一列表",
                    "score_impact": -8.0,
                    "suggestion": "在 clone() 中添加：cloned.scientificInstruments = new ArrayList<>(this.scientificInstruments);",
                    "location": "ExplorerProbe.clone()",
                })
                score -= 8.0

    # 16. 检查 `loadCargo` 方法体是否为空
    if "class CargoShuttle" in code_text:
        load_cargo = re.search(
            r'public\s+void\s+loadCargo\s*\(\s*double\s+\w+\s*\)\s*\{([^}]*)\}',
            code_text
        )
        if load_cargo and not load_cargo.group(1).strip():
            issues_data.append({
                "type": "empty_load_cargo",
                "severity": "error",
                "class": "CargoShuttle",
                "description": "loadCargo() 方法体为空，未实现增加货舱容量的逻辑",
                "score_impact": -5.0,
                "suggestion": "请在 loadCargo 中添加：this.cargoCapacity += amount;",
                "location": "CargoShuttle.loadCargo()",
            })
            score -= 5.0

    score = max(0, score)

    issues = [
        {
            "description": i["description"],
            "severity": i["severity"],
            "suggestion": i["suggestion"],
            "location": i.get("location", ""),
        }
        for i in issues_data
    ]

    if not issues:
        issues.append({
            "description": "代码结构完整，未发现明显错误",
            "severity": "info",
            "suggestion": "请检查逻辑正确性，并确保符合题目要求",
            "location": "全局",
        })

    return {
        "score": round(score, 1),
        "total_score": 100.0,
        "issues": issues,
        "summary": f"共发现 {len(issues)} 个问题，综合得分 {round(score, 1)}/100",
    }


def _build_comments_xml(issues: List[dict]) -> str:
    """构建 `word/comments.xml` 的完整内容。

    批注内容质量标准：
    1. 指出具体错误位置和问题
    2. 解释为什么这是问题
    3. 提供正确的修改方法
    4. 如果适用，给出正确的代码示例
    """
    from docx.oxml.ns import qn
    W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

    lines = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        f'<w:comments xmlns:w="{W_NS}">',
    ]

    for idx, issue in enumerate(issues):
        cid = str(idx)
        sev = issue.get("severity", "warning")
        sev_label = {"error": "错误", "warning": "警告", "info": "提示"}.get(sev, "提示")
        desc = issue.get("description", "")
        suggestion = issue.get("suggestion", "")
        location = issue.get("location", "")
        author = "Kimi AI 批改助手"
        initials = "AI"
        date = datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")

        # 构建详细的批注内容
        comment_parts = []

        # 第一部分：错误类型标签
        comment_parts.append(f"[{sev_label}]")

        # 第二部分：问题描述（简洁）
        if location and location != "全局":
            comment_parts.append(f"位置：{location}")
        comment_parts.append(f"问题：{desc}")

        # 第三部分：修改建议（详细）
        if suggestion:
            comment_parts.append(f"建议：{suggestion}")

        # 第四部分：如果是代码错误，添加相关提示
        course_hint = str(issue.get("course") or "").lower()
        code_context = any(token in course_hint for token in ("java", "code", "oop", "program"))
        if code_context and ("this" in suggestion.lower() or "this" in desc.lower()):
            comment_parts.append("提示：使用 this 关键字区分成员变量和局部变量")
        if code_context and ("static" in suggestion.lower() or "this" in suggestion.lower()):
            comment_parts.append("注意：静态方法中不能使用 this 关键字")
        if code_context and "clone" in desc.lower():
            comment_parts.append("提示：深拷贝需要克隆所有可变对象")
        if code_context and "super" in suggestion.lower():
            comment_parts.append("提示：子类构造函数必须先调用父类构造函数")

        # 组合最终批注文本
        comment_text = " | ".join(comment_parts)
        sev_color = "C00000" if sev == "error" else ("E36C09" if sev == "warning" else "00B050")
        # `sugg_text` 固定取 `suggestion`，不能使用 `comment_parts[-1]`
        # 因为末位元素可能是 Java 专项硬编码提示，而不是 Kimi 生成的修改建议
        sugg_text = suggestion or (comment_parts[-1] if len(comment_parts) > 2 else "")

        # 构建 XML 片段
        comment_xml = (
            f"<w:p>"
            f"<w:pPr><w:pStyle w:val=\"a9\"/></w:pPr>"
            f"<w:r>"
            f"<w:rPr><w:rStyle w:val=\"a8\"/></w:rPr>"
            f"<w:annotationRef/>"
            f"</w:r>"
            f"<w:r>"
            f"<w:rPr><w:b/><w:color w:val=\"{sev_color}\"/></w:rPr>"
            f"<w:t xml:space=\"preserve\">{sev_label}：</w:t>"
            f"</w:r>"
            f"<w:r>"
            f"<w:t xml:space=\"preserve\">{_escape_xml(desc)}</w:t>"
            f"</w:r>"
            f"<w:r>"
            f"<w:br/>"
            f"</w:r>"
            f"<w:r>"
            f"<w:rPr><w:color w:val=\"0070C0\"/></w:rPr>"
            f"<w:t xml:space=\"preserve\">→ {_escape_xml(sugg_text)}</w:t>"
            f"</w:r>"
            f"</w:p>"
        )

        lines.append(
            f'<w:comment w:id="{cid}" '
            f'w:author="{_escape_xml(author)}" '
            f'w:date="{date}" '
            f'w:initials="{initials}">'
            f"{comment_xml}"
            f"</w:comment>"
        )

    lines.append("</w:comments>")
    return "\n".join(lines)


def _escape_xml(text: str) -> str:
    """简单 XML 字符转义"""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _norm_ws(s: str) -> str:
    """去除空白 + 去除括号及其内容（用于中文章节种子匹配）"""
    if not s:
        return ""
    s = re.sub(r"\s+", "", s)
    s = re.sub(r"[（(][^）)]*[）)]", "", s)
    return s


def _location_hints(location: str) -> List[str]:
    """
    从 issue 的 location 字段生成可在正文中匹配的短语列表。
    - 去掉括号及内容（如「实验数据记录（3步）」→「实验数据记录」）
    - 用罗马数字/英文小节名映射中文章节种子
    - 同时保留原始 location（用于包含匹配）
    """
    if not (location or "").strip():
        return []
    s0 = (location or "").strip()
    if s0.lower() in ("全局", "全局。", "n/a", "无", "未知", "none", "null", ""):
        return []

    s = s0
    for pfx in ("位置:", "位置：", "Location:", "LOCATION:", "Section:", "章节:", "章节：", "在", "位于"):
        if s.startswith(pfx):
            s = s[len(pfx) :].strip()
        elif s.lower().startswith(pfx.lower()):
            s = s[len(pfx) :].strip()

    hints: List[str] = []

    # 原始 location（保留，用于原文精确匹配）
    if len(s) >= 2:
        hints.append(s)

    # 去掉括号后的纯文本（用于章节种子匹配）
    bracket_free = re.sub(r"[（(][^）)]*[）)]", "", s).strip()
    if len(bracket_free) >= 2 and bracket_free != s:
        hints.append(bracket_free)

    low = bracket_free.lower()

    roman_map = {
        "i.": ["一、", "一．", "一.", "实验原理", "原理与实验内容", "实验原理与实验内容", "实验内容"],
        "ii.": ["二、", "二．", "实验仪器", "仪器"],
        "iii.": ["三、", "三．", "实验数据", "数据记录", "实验数据记录", "实验记录"],
        "iv.": ["四、", "四．", "数据分析", "实验数据分析", "结论", "分析及结论", "实验分析"],
        "v.": ["五、", "五．", "思考题"],
        "vi.": ["六、", "六．"],
        "1.": ["一、", "实验原理", "实验原理与实验内容"],
        "2.": ["二、", "实验仪器"],
        "3.": ["三、", "实验数据", "实验数据记录"],
        "4.": ["四、", "数据分析", "实验数据分析"],
        "5.": ["五、", "思考题"],
    }
    for key, seeds in roman_map.items():
        if low.startswith(key) or low.replace(".", "") == key.replace(".", "") or f" {key}" in low:
            hints.extend(seeds)

    en_to_zh = [
        ("lab principles", ["一、", "实验原理", "实验原理与实验内容"]),
        ("principles and content", ["一、", "实验原理", "实验原理与实验内容"]),
        ("lab equipment", ["二、", "实验仪器", "仪器"]),
        ("equipment", ["二、", "实验仪器"]),
        ("lab data", ["三、", "实验数据", "实验数据记录"]),
        ("data recording", ["三、", "实验数据", "实验数据记录"]),
        ("data analysis", ["四、", "数据分析", "实验数据分析"]),
        ("analysis", ["四、", "数据分析"]),
        ("conclusion", ["四、", "结论", "数据分析"]),
        ("thinking questions", ["五、", "思考题"]),
        ("questions", ["五、", "思考题"]),
    ]
    for en, seeds in en_to_zh:
        if en in low:
            hints.extend(seeds)

    for frag in re.findall(r"[一二三四五六七八九十]+[、.．][^\s，,;；（()）]{1,30}", bracket_free):
        hints.append(frag.strip())

    out: List[str] = []
    seen: set = set()
    for h in hints:
        t = (h or "").strip()
        if len(t) < 2:
            continue
        k = _norm_ws(t).lower()
        if k not in seen:
            seen.add(k)
            out.append(t)
    return out


def _anchor_tokens(anchor: str) -> List[str]:
    tokens = []
    tokens.extend(re.findall(r'=[A-Z]+\([^)\n]+\)', anchor or ''))
    tokens.extend(re.findall(r'\b[A-Z]+\d+(?::[A-Z]+\d+)?\b', anchor or ''))
    tokens.extend(re.findall(r'"([^"]+)"|“([^”]+)”|`([^`]+)`', anchor or ''))
    flat = [token for group in tokens for token in (group if isinstance(group, tuple) else (group,)) if token]
    flat.extend(re.findall(r'[A-Za-z_]\w+|[\u4e00-\u9fff]{2,}', anchor or ''))
    deduped = []
    seen = set()
    for token in flat:
        lowered = token.lower()
        if lowered not in seen:
            seen.add(lowered)
            deduped.append(token)
    return deduped


def _score_anchor_paragraph(anchor: str, norm_anchor: str, para_data: dict) -> int:
    para_text = para_data["text"]
    norm_para = para_data["norm"]
    para_lower = para_data["lower"]
    is_header_like = para_data.get("is_header_like", False)

    score = 0
    if anchor and anchor in para_text:
        score += 1000
    elif norm_anchor and norm_anchor in norm_para:
        score += 900

    for token in _anchor_tokens(anchor):
        lowered = token.lower()
        if token in para_text:
            if token.startswith("="):
                score += 220
            elif re.fullmatch(r'[A-Z]+\d+(?::[A-Z]+\d+)?', token):
                score += 160
            else:
                score += 60
        elif lowered in para_lower:
            score += 20

    if is_header_like:
        score -= 500  # 封面/题头行强力降权，防止泛词（如"Excel"）误命中标题
    return score


def _add_comment_refs_to_run(run_el, cid: str, w_ns: str) -> None:
    """
    向段落中注入批注范围标记。
    正确 OOXML 结构（所有批注标记均为 w:p 的直接子元素）：

        <w:p>
          <w:commentRangeStart w:id="X"/>
          <w:r><w:t>被标注的文本</w:t></w:r>
          <w:commentRangeEnd   w:id="X"/>
          <w:r><w:rPr><w:rStyle w:val="CommentReference"/></w:rPr>
               <w:commentReference w:id="X"/></w:r>
        </w:p>
    """
    # 找到段落 (w:p)
    parent = run_el.getparent()
    if parent is None:
        return

    if parent.tag == f"{{{w_ns}}}p":
        para = parent
    else:
        # `run` 可能被 `w:hyperlink`、`w:del` 等节点包裹
        para = parent.getparent()
        if para is None or para.tag != f"{{{w_ns}}}p":
            return

    # 检查该段落是否已有同一 `id` 的 `commentRangeStart`，防止重复注入
    existing = para.find(f"{{{w_ns}}}commentRangeStart[@{{{w_ns}}}id='{cid}']")
    if existing is not None:
        return  # 已注入过

    # 定位 `run` 在当前段落中的位置
    children = list(para)
    try:
        run_idx = children.index(run_el)
    except ValueError:
        return

    # 1. 将 `commentRangeStart` 插入到 `run` 之前
    commentRangeStart = OxmlElement("w:commentRangeStart")
    commentRangeStart.set(f"{{{w_ns}}}id", cid)
    para.insert(run_idx, commentRangeStart)

    # 2. 将 `commentRangeEnd` 插入到 `run` 之后；`run_idx+1` 是因为前面刚插入了一个元素
    commentRangeEnd = OxmlElement("w:commentRangeEnd")
    commentRangeEnd.set(f"{{{w_ns}}}id", cid)
    para.insert(run_idx + 2, commentRangeEnd)

    # 3. 插入 `commentReference` 对应的 `run`，紧跟在 `commentRangeEnd` 之后
    ref_run = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    rStyle = OxmlElement("w:rStyle")
    rStyle.set(f"{{{w_ns}}}val", "CommentReference")
    rPr.append(rStyle)
    ref_run.append(rPr)
    commentRef = OxmlElement("w:commentReference")
    commentRef.set(f"{{{w_ns}}}id", cid)
    ref_run.append(commentRef)
    para.insert(run_idx + 3, ref_run)


def _strip_existing_docx_comments(content: bytes) -> bytes:
    import logging
    try:
        original_zf = zipfile.ZipFile(io.BytesIO(content), "r")
    except zipfile.BadZipFile:
        return content

    try:
        from lxml import etree

        W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
        REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"

        document_xml = original_zf.read("word/document.xml")
        document_tree = etree.fromstring(document_xml)
        nsmap = {"w": W_NS}

        removed_any = False
        for xpath in (".//w:commentRangeStart", ".//w:commentRangeEnd", ".//w:commentReference"):
            for el in document_tree.findall(xpath, nsmap):
                parent = el.getparent()
                if parent is not None:
                    parent.remove(el)
                    removed_any = True

        content_types_xml = original_zf.read("[Content_Types].xml")
        content_types_tree = etree.fromstring(content_types_xml)
        for override in content_types_tree.findall(f".//{{{CT_NS}}}Override"):
            part_name = override.get("PartName", "")
            if part_name in {
                "/word/comments.xml",
                "/word/commentsExtended.xml",
                "/word/commentsIds.xml",
            }:
                parent = override.getparent()
                if parent is not None:
                    parent.remove(override)
                    removed_any = True

        rels_path = "word/_rels/document.xml.rels"
        rels_xml = original_zf.read(rels_path)
        rels_tree = etree.fromstring(rels_xml)
        for rel in rels_tree.findall(f".//{{{REL_NS}}}Relationship"):
            target = rel.get("Target", "")
            if target in {"comments.xml", "commentsExtended.xml", "commentsIds.xml"}:
                parent = rel.getparent()
                if parent is not None:
                    parent.remove(rel)
                    removed_any = True

        if not removed_any and not any(
            name in original_zf.namelist()
            for name in ("word/comments.xml", "word/commentsExtended.xml", "word/commentsIds.xml")
        ):
            return content


        # 验证 XML 有效性
        try:
            etree.fromstring(document_xml)
        except Exception:
            return content

        new_document_xml = etree.tostring(document_tree, xml_declaration=True, encoding="UTF-8", standalone="no")
        new_content_types_xml = etree.tostring(content_types_tree, xml_declaration=True, encoding="UTF-8", standalone="no")
        new_rels_xml = etree.tostring(rels_tree, xml_declaration=True, encoding="UTF-8", standalone="no")

        output = io.BytesIO()
        excluded = {"word/comments.xml", "word/commentsExtended.xml", "word/commentsIds.xml"}
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as out_zf:
            for item in original_zf.infolist():
                if item.filename in excluded:
                    continue
                if item.filename == "word/document.xml":
                    out_zf.writestr(item, new_document_xml)
                elif item.filename == "[Content_Types].xml":
                    out_zf.writestr(item, new_content_types_xml)
                elif item.filename == rels_path:
                    out_zf.writestr(item, new_rels_xml)
                else:
                    out_zf.writestr(item, original_zf.read(item.filename))
        output.seek(0)
        return output.read()
    except Exception:
        return content
    finally:
        original_zf.close()


def add_comments_to_docx(content: bytes, issues: List[dict], course: str = "Java OOP") -> bytes:
    """
    向 docx 文件注入 Word 批注（sidebar comment），批注锚点优先落在正文对应小节/关键词处。

    策略：
    1. 用 location 扩展出中英文章节别名，在正文段落中匹配（解决英文 location vs 中文标题）
    2. 再用 description/location/suggestion 中的代码类名等关键词匹配
    3. 仅对仍无法定位的 issue 在文末追加批注锚点（避免所有批注挤在「索引」段）

    性能优化：
    - 预处理段落文本，一次性提取所有段落内容
    - 限制每个 issue 的关键词数量
    - 单轮遍历完成所有匹配
    """
    from docx.oxml import OxmlElement

    content = _strip_existing_docx_comments(content)
    if not issues:
        return content

    W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    w_ns = f"{{{W_NS}}}"
    CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
    REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"

    # ---- 1. 解析原始压缩包 ----
    try:
        original_zf = zipfile.ZipFile(io.BytesIO(content), "r")
    except zipfile.BadZipFile:
        return content

    # ---- 2. 读取主文档 XML ----
    doc_xml_bytes = original_zf.read("word/document.xml")
    from lxml import etree
    tree = etree.fromstring(doc_xml_bytes)
    nsmap = {"w": W_NS}
    body = tree.find(".//w:body", nsmap)
    if body is None:
        return content

    # ---- 3. 预处理段落文本（一次性提取，避免重复遍历）----
    paragraphs = body.findall("w:p", nsmap)
    para_texts = []
    for para in paragraphs:
        texts = []
        for t_el in para.findall(".//w:t", nsmap):
            if t_el.text:
                texts.append(t_el.text)
        para_text = "".join(texts)
        stripped = para_text.strip()
        # 封面/题头行：包含这些关键词的段落不应作为批注锚点，打低分
        is_header_like = (
            (("实验课程" in stripped or "实验名称" in stripped)
             and ("：" in stripped or ":" in stripped))
            or stripped.startswith("实验课程")
            or stripped.startswith("实验名称")
            or (("班" in stripped and "级" in stripped and "学" in stripped and "号" in stripped))
            or (("姓" in stripped and "名" in stripped and "实验日期" in stripped))
            or stripped == "实验报告"
            or (len(stripped) < 6 and re.search(r'^[一二三四五六七八九十]+[、．.]', stripped))
        )
        para_texts.append({
            "text": para_text,
            "norm": _norm_ws(para_text),
            "lower": para_text.lower(),
            "para": para,
            "is_header_like": is_header_like,
        })

    # ---- 4. 为每个问题项构建匹配关键词列表（限制数量，避免噪声）----
    import re as _re
    MAX_KEYWORDS_PER_ISSUE = 10  # 限制每个问题项的关键词数量

    issue_keywords = []
    for idx, issue in enumerate(issues):
        desc = issue.get("description", "")
        location = issue.get("location", "")
        suggestion = issue.get("suggestion", "")
        issue["course"] = course

        # 从问题描述、定位信息和修改建议中提取关键词
        raw_tokens = (
            _re.findall(r'[A-Z][a-z]\w*', desc) +
            _re.findall(r'[A-Z]{2,}(?:\.[A-Z]+)*', desc) +
            _re.findall(r'[A-Z][a-z]+(?:\.[A-Z]+)*', desc) +
            _re.findall(r'[A-Z][a-z]\w*', location) +
            _re.findall(r'[A-Z]{2,}', location) +
            _re.findall(r'[A-Z][a-z]\w*', suggestion)
        )

        # 清洗并去重
        clean_tokens = []
        seen_lower = set()
        for t in raw_tokens:
            if t.isascii() and len(t) >= 2:
                for part in t.split('.'):
                    pl = part.lower()
                    if pl not in seen_lower and len(part) >= 2:
                        seen_lower.add(pl)
                        clean_tokens.append(part)

        # 根据定位信息补充关键词
        if "EngineConfig" in location:
            clean_tokens.extend(["EngineConfig", "engineID", "constructor"])
        elif "Spaceship" in location:
            clean_tokens.extend(["Spaceship", "getTotalInstances", "clone"])
        elif "CargoShuttle" in location:
            clean_tokens.extend(["CargoShuttle", "cargoCapacity"])
        elif "ExplorerProbe" in location:
            clean_tokens.extend(["ExplorerProbe", "scientificInstruments", "ArrayList"])

        # 根据修改建议补充关键词
        if "this" in suggestion.lower():
            clean_tokens.append("this")
        if "static" in suggestion.lower():
            clean_tokens.append("static")
        if "super" in suggestion.lower():
            clean_tokens.append("super")
        if "clone" in suggestion.lower() or "clone" in desc.lower():
            clean_tokens.append("clone")
        if "Comparable" in suggestion or "Comparable" in desc:
            clean_tokens.append("Comparable")
        if "ArrayList" in suggestion or "ArrayList" in desc:
            clean_tokens.append("ArrayList")

        # 最终去重并限制数量
        unique_kws = list(dict.fromkeys(clean_tokens))[:MAX_KEYWORDS_PER_ISSUE]

        loc_hints = _location_hints(location)
        anchor = str(issue.get("anchor_snippet") or issue.get("anchor") or "").strip()

        # 额外增强：直接从 `location` 文本中提取更多种子提示
        extra_hints = []
        for src in [location or "", anchor]:
            src = src.strip()
            if not src:
                continue
            for pfx in ("位置:", "位置：", "在", "位于", "步骤", "操作"):
                if src.startswith(pfx):
                    src = src[len(pfx):].strip()
            for m in re.finditer(r"第[一二三四五六七八九十\d]+[节步部分章节]", src):
                t = m.group().strip()
                if len(t) >= 3 and t not in extra_hints:
                    extra_hints.append(t)
            bare = re.sub(r"[（(][^）)]*[）)]", "", src).strip()
            if bare and bare != src and len(bare) >= 2:
                extra_hints.append(bare)
        loc_hints = extra_hints + loc_hints

        # 预先计算归一化后的锚点文本
        norm_anchor = _norm_ws(anchor) if anchor else ""

        issue_keywords.append({
            "idx": idx,
            "cid": str(idx),
            "keywords": unique_kws,
            "location_hints": loc_hints,
            "anchor": anchor,
            "norm_anchor": norm_anchor,
            "matched": False,
            "matched_para_idx": -1
        })

    # ---- 5. 先利用 `anchor_snippet` 全局挑选最可能的正文段落 ----
    def _inject_on_first_text_run(para_idx: int, issue: dict) -> None:
        para = para_texts[para_idx]["para"]
        for run in para.findall("w:r", nsmap):
            t_el = run.find("w:t", nsmap)
            if t_el is not None and (t_el.text or "").strip():
                _add_comment_refs_to_run(run, issue["cid"], W_NS)
                issue["matched"] = True
                issue["matched_para_idx"] = para_idx
                return

    for issue in issue_keywords:
        anchor = issue.get("anchor") or ""
        if not anchor:
            continue
        best_idx = -1
        best_score = 0
        for para_idx, para_data in enumerate(para_texts):
            score = _score_anchor_paragraph(anchor, issue.get("norm_anchor") or "", para_data)
            if score > best_score:
                best_score = score
                best_idx = para_idx
        if best_idx >= 0 and best_score >= 120:
            _inject_on_first_text_run(best_idx, issue)

    # ---- 6. 单轮遍历剩余段落，按 `location` 与关键词继续回退匹配 ----
    def _inject_on_first_text_run(para_idx: int, issue: dict) -> None:
        para = para_texts[para_idx]["para"]
        for run in para.findall("w:r", nsmap):
            t_el = run.find("w:t", nsmap)
            if t_el is not None and (t_el.text or "").strip():
                _add_comment_refs_to_run(run, issue["cid"], W_NS)
                issue["matched"] = True
                issue["matched_para_idx"] = para_idx
                return

    for para_idx, para_data in enumerate(para_texts):
        para_text = para_data["text"]
        norm_para = para_data["norm"]
        para_lower = para_data["lower"]

        if not para_text.strip():
            continue

        for issue in issue_keywords:
            if issue["matched"]:
                continue

            # 6a. 之前已做过 `anchor` 全局挑选，这里只处理未命中的补充情况
            if issue["anchor"]:
                anchor_hit = issue["anchor"] in para_text or issue["norm_anchor"] in norm_para
                if anchor_hit and not para_data.get("is_header_like"):
                    _inject_on_first_text_run(para_idx, issue)
                    continue

            # 6b. 根据 `location` 的别名提示匹配小节标题
            if not issue["matched"]:
                for hint in issue.get("location_hints") or []:
                    nh = _norm_ws(hint)
                    if len(nh) < 2:
                        continue
                    if nh in norm_para or hint in para_text:
                        _inject_on_first_text_run(para_idx, issue)
                        break

            # 6c. 关键词匹配，例如代码标识符
            if not issue["matched"]:
                for kw in issue["keywords"]:
                    if kw.lower() in para_lower:
                        _inject_on_first_text_run(para_idx, issue)
                        break

    unmatched = [i for i in issue_keywords if not i["matched"]]

    # ---- 7. 仅对未能定位到正文的批注在文末补锚，避免重复编号和过度堆叠 ----
    if unmatched:
        empty_p = etree.SubElement(body, f"{w_ns}p")
        etree.SubElement(empty_p, f"{w_ns}r")

        title_p = etree.SubElement(body, f"{w_ns}p")
        title_r = etree.SubElement(title_p, f"{w_ns}r")
        title_rPr = etree.SubElement(title_r, f"{w_ns}rPr")
        etree.SubElement(title_rPr, f"{w_ns}b")
        title_t = etree.SubElement(title_r, f"{w_ns}t")
        title_t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        title_t.text = "=== 以下批注未能在正文中自动定位，请手动对照 location 查看 ==="

        for issue in unmatched:
            idx = issue["idx"]
            issue_data = issues[idx]
            sev = issue_data.get("severity", "info")
            desc = issue_data.get("description", "")
            suggestion = issue_data.get("suggestion", "")
            location = issue_data.get("location", "")
            cid = issue["cid"]
            sev_icon = {"error": "[错误]", "warning": "[警告]", "info": "[提示]"}.get(sev, "[*]")

            p_el = etree.SubElement(body, f"{w_ns}p")
            commentRangeStart = etree.SubElement(p_el, f"{w_ns}commentRangeStart")
            commentRangeStart.set(f"{{{W_NS}}}id", cid)

            first_r = etree.SubElement(p_el, f"{w_ns}r")
            if location and location != "全局":
                content_text = f"{sev_icon} {desc} (位置: {location})"
            else:
                content_text = f"{sev_icon} {desc}"
            first_t = etree.SubElement(first_r, f"{w_ns}t")
            first_t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            first_t.text = content_text

            commentRangeEnd = etree.SubElement(p_el, f"{w_ns}commentRangeEnd")
            commentRangeEnd.set(f"{{{W_NS}}}id", cid)

            ref_r = etree.SubElement(p_el, f"{w_ns}r")
            ref_rPr = etree.SubElement(ref_r, f"{w_ns}rPr")
            ref_rStyle = etree.SubElement(ref_rPr, f"{w_ns}rStyle")
            ref_rStyle.set(f"{{{W_NS}}}val", "CommentReference")
            commentRef = etree.SubElement(ref_r, f"{w_ns}commentReference")
            commentRef.set(f"{{{W_NS}}}id", cid)

            if suggestion:
                sugg_r = etree.SubElement(p_el, f"{w_ns}r")
                sugg_rPr = etree.SubElement(sugg_r, f"{w_ns}rPr")
                etree.SubElement(sugg_rPr, f"{w_ns}i")
                sugg_t = etree.SubElement(sugg_r, f"{w_ns}t")
                sugg_t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                sugg_t.text = f"  → {suggestion}"

    new_doc_xml = etree.tostring(tree, xml_declaration=True, encoding="UTF-8", standalone=True)

    # ---- 8. 构建批注 XML ----
    comments_xml_str = _build_comments_xml(issues)
    comments_xml_bytes = comments_xml_str.encode("utf-8")

    # ---- 9. 更新 `[Content_Types].xml` ----
    ct_xml_bytes = original_zf.read("[Content_Types].xml")
    ct_tree = etree.fromstring(ct_xml_bytes)
    CT = f"{{{CT_NS}}}"
    existing_override = ct_tree.find(f".//{{{CT_NS}}}Override[@PartName='/word/comments.xml']")
    if existing_override is None:
        override = etree.SubElement(ct_tree, f"{CT}Override")
        override.set("PartName", "/word/comments.xml")
        override.set(
            "ContentType",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"
        )
    new_ct_xml = etree.tostring(ct_tree, xml_declaration=True, encoding="UTF-8", standalone=True)

    # ---- 10. 更新 `word/_rels/document.xml.rels` ----
    rels_xml_bytes = original_zf.read("word/_rels/document.xml.rels")
    rels_tree = etree.fromstring(rels_xml_bytes)
    REL = f"{{{REL_NS}}}"
    existing_rel = rels_tree.find(f".//{{{REL_NS}}}Relationship[@Target='comments.xml']")
    if existing_rel is None:
        new_rel = etree.SubElement(rels_tree, f"{REL}Relationship")
        max_id = 0
        for rel in rels_tree.findall(f"{{{REL_NS}}}Relationship"):
            rid = rel.get("Id", "")
            if rid.startswith("rId"):
                try:
                    max_id = max(max_id, int(rid[3:]))
                except ValueError:
                    pass
        new_rel.set("Id", f"rId{max_id + 1}")
        new_rel.set("Type", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments")
        new_rel.set("Target", "comments.xml")
    new_rels_xml = etree.tostring(rels_tree, xml_declaration=True, encoding="UTF-8", standalone=True)

    # ---- 11. 重新打包压缩文档 ----
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as out_zf:
        for item in original_zf.infolist():
            if item.filename == "word/document.xml":
                out_zf.writestr(item, new_doc_xml)
            elif item.filename == "[Content_Types].xml":
                out_zf.writestr(item, new_ct_xml)
            elif item.filename == "word/_rels/document.xml.rels":
                out_zf.writestr(item, new_rels_xml)
            elif item.filename == "word/comments.xml":
                out_zf.writestr(item, comments_xml_bytes)
            else:
                out_zf.writestr(item, original_zf.read(item.filename))
        # 如果原压缩包里没有 comments.xml，则补写进去
        if "word/comments.xml" not in original_zf.namelist():
            out_zf.writestr(
                zipfile.ZipInfo("word/comments.xml"),
                comments_xml_bytes
            )

    original_zf.close()
    output.seek(0)
    return output.read()


# ==========================
# API 接口
# ==========================

@router.post("/grade", response_model=ResponseModel)
async def grade_homework(
    homework_id: str = Form(...),
    student_id: str = Form(...),
    course: str = Form(None),
    file: UploadFile = File(...),
):
    """
    AI批改作业文件
    """
    ensure_bucket()

    content = await file.read()
    original_filename = file.filename or "homework.docx"
    review_id = f"review_{homework_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    source_type = "document"
    review_details: dict = {}
    issues: List[dict] = []
    extracted_text = ""

    # `course` 推断顺序：表单参数 > 文件名或内容推断 > `"通用"`
    if not course or course.strip() == "":
        course = _infer_course_from_context(original_filename, "") or "通用"

    if detect_homework_image_mime(file.content_type, original_filename):
        source_type = "image"
        image_mime = detect_homework_image_mime(file.content_type, original_filename) or "image/png"
        vision = await grade_homework_image_with_local_vlm(content, image_mime)
        issues = vision.get("issues") or []
        marks = vision.get("marks") or []
        graded_content = draw_grade_marks_on_image(content, marks)
        graded_filename = f"{os.path.splitext(original_filename)[0]}_grade.png"
        graded_content_type = "image/png"
        score = float(vision.get("score", 100))
        total_score = float(vision.get("total_score", 100))
        summary = vision.get("summary") or f"得分 {score}/{total_score}"
        review_details = {
            "summary": summary,
            "marks": marks,
            "graded_image": True,
            "overlay_preview_url": None,
            "runtime_status": _build_grading_runtime_status(vision),
            "primary_grader": vision.get("primary_grader"),
            "auxiliary_grader": vision.get("auxiliary_grader"),
            "kimi_assisted": vision.get("kimi_assisted", False),
            "kimi_assist_mode": vision.get("kimi_assist_mode"),
            "kimi_verdict": vision.get("kimi_verdict"),
            "kimi_confidence": vision.get("kimi_confidence"),
            "agreement_with_local": vision.get("agreement_with_local"),
            "final_decision_source": vision.get("final_decision_source"),
            "grading_trace": vision.get("grading_trace"),
        }
        grading_model = "direct-image-review"
    elif _is_source_code_file(original_filename, file.content_type):
        source_type = "document"
        extracted_text = _read_source_code_text(content)
        rule_result = grade_java_code(extracted_text)
        kimi_result = {}
        if _is_kimi_api_configured():
            kimi_result = await _review_java_code_with_kimi(extracted_text, course)

        # 合并结果：以 Kimi 为主，静态规则补齐 Kimi 遗漏的问题
        kimi_issues = (kimi_result.get("issues") if kimi_result else None) or []
        rule_issues = rule_result.get("issues", [])

        if kimi_issues and rule_issues:
            # 找出规则引擎发现但 Kimi 未提及的错误类型，并按 `location` 去重
            kimi_locations = {
                str(iss.get("location", "")).lower() + str(iss.get("description", ""))[:20].lower()
                for iss in kimi_issues
            }
            supplemental = []
            for r_iss in rule_issues:
                r_key = str(r_iss.get("location", "")).lower() + str(r_iss.get("description", ""))[:20].lower()
                # 只要规则结果与 Kimi 现有批注描述没有重叠，就补充进去
                if not any(
                    (r_iss.get("location", "") or "").lower() in k_loc
                    or (r_iss.get("description", "") or "")[:15].lower() in k_desc
                    for k_loc, k_desc in (
                        (str(k.get("location", "")).lower(), str(k.get("description", "")).lower())
                        for k in kimi_issues
                    )
                ):
                    supplemental.append(r_iss)
            issues = kimi_issues + supplemental
        else:
            issues = kimi_issues or rule_issues

        # 分数以 Kimi 结果为主；若 Kimi 缺少分数，则回退到规则分
        score = kimi_result.get("score") if kimi_result and kimi_result.get("score") is not None else float(rule_result.get("score", 0))
        total_score = float((kimi_result.get("total_score") if kimi_result else None) or rule_result.get("total_score", 100))
        summary = (kimi_result.get("summary") if kimi_result else None) or rule_result.get("summary") or ""
        if supplemental if kimi_issues else False:
            summary += f"（规则引擎额外补充 {len(supplemental)} 条）"
        source_docx = _build_code_source_docx_bytes(extracted_text, original_filename)
        annotated_input_name = f"{os.path.splitext(original_filename)[0]}.docx"
        graded_content, graded_filename, graded_content_type = annotate_review_artifact(source_docx, annotated_input_name, issues, course)
        review_details = {
            "summary": summary,
            "rule_review": rule_result,
            "kimi_review": kimi_result if kimi_result else None,
            "primary_grader": "rule_based_java",
            "auxiliary_grader": "kimi" if kimi_result else None,
            "kimi_assisted": bool(kimi_result),
            "kimi_assist_mode": getattr(settings, "KIMI_ASSIST_MODE", "always"),
            "kimi_verdict": "code_reviewed" if kimi_result else None,
            "kimi_confidence": kimi_result.get("score") if kimi_result and kimi_result.get("score") is not None else None,
            "final_decision_source": "rule_java_with_kimi" if kimi_result else "rule_java_only",
        }
        grading_model = "direct-java-review"
    else:
        extracted_text = await extract_review_source_text(content, original_filename)
        is_pdf_source = is_pdf_file(original_filename, content)
        unreadable_document = not extracted_text.strip()
        if unreadable_document:
            kimi_result = _build_unreadable_document_result(original_filename)
            extracted_text = f"Original file: {original_filename}\n\nThis document could not be parsed automatically."
        elif _looks_like_excel_experiment_report(original_filename, course, extracted_text):
            assignment_text = await _load_assignment_reference_text(course, original_filename)
            teacher_reference_records = _load_teacher_reference_records(course, original_filename)
            if not teacher_reference_records:
                repo_root = Path(__file__).resolve().parents[4]
                teacher_candidates = [
                    repo_root / "output" / "case_batch_input_ascii" / "intro_excel_report.docx",
                    repo_root / "output" / "case_batch_outputs" / "02_intro_excel_report_docx.docx",
                ]
                for candidate in teacher_candidates:
                    if candidate.exists():
                        teacher_reference_records = _seed_teacher_reference_records(course, candidate)
                        if teacher_reference_records:
                            break
            kimi_result = grade_excel_report_against_assignment(
                extracted_text,
                assignment_text,
                teacher_reference_records=teacher_reference_records,
            )
        else:
            kimi_result = {}
            if _is_kimi_api_configured():
                kimi_result = await _review_text_document_with_kimi(extracted_text, course)

            # 若文档内含 `Java` 代码，则额外执行静态规则，补齐 Kimi 遗漏的问题
            kimi_issues = kimi_result.get("issues") or []
            if _looks_like_source_code(extracted_text) and kimi_issues:
                rule_result = grade_java_code(extracted_text)
                supplemental = [
                    r for r in rule_result.get("issues", [])
                    if not any(
                        (r.get("location", "") or "").lower() in str(k.get("location", "")).lower()
                        or (r.get("description", "") or "")[:15].lower() in str(k.get("description", "")).lower()
                        for k in kimi_issues
                    )
                ]
                if supplemental:
                    kimi_issues = kimi_issues + supplemental
                    kimi_result = dict(kimi_result)
                    kimi_result["summary"] = (kimi_result.get("summary") or "") + f"（规则引擎补充 {len(supplemental)} 条）"

        issues = kimi_result.get("issues") or []
        if is_pdf_source and issues:
            issues = localize_pdf_issues_to_blocks(content, issues)
        score = kimi_result.get("score") if kimi_result.get("score") is not None else (100.0 if not issues else 70.0)
        total_score = float(kimi_result.get("total_score", 100) or 100)
        summary = kimi_result.get("summary") or ("文档未发现明显问题。" if not issues else "文档存在若干需要修改的问题。")
        if is_pdf_source:
            graded_content, graded_filename, graded_content_type = annotate_review_artifact(content, original_filename, issues, course)
        else:
            docx_source = content if _docx_has_main_document(content) else _build_text_source_docx_bytes(original_filename, extracted_text)
            synthetic_name = original_filename if _docx_has_main_document(content) else f"{os.path.splitext(original_filename)[0]}.docx"
            graded_content, graded_filename, graded_content_type = annotate_review_artifact(docx_source, synthetic_name, issues, course)
        review_details = {
            "summary": summary,
            "kimi_review": kimi_result if kimi_result else None,
            "primary_grader": "kimi_document_direct",
            "auxiliary_grader": None,
            "kimi_assisted": bool(kimi_result),
            "kimi_assist_mode": getattr(settings, "KIMI_ASSIST_MODE", "always"),
            "kimi_verdict": "document_reviewed" if kimi_result else None,
            "final_decision_source": "kimi_document_direct",
        }
        grading_model = "direct-document-review"

    object_name = f"{student_id}/{review_id}/{graded_filename}"
    graded_file_url = upload_review_artifact(object_name, graded_content, graded_content_type)
    if source_type == "image":
        review_details["overlay_preview_url"] = graded_file_url

    raw_payload = {
        "review_id": review_id,
        "homework_id": homework_id,
        "student_id": student_id,
        "original_filename": original_filename,
        "graded_filename": graded_filename,
        "graded_file_url": graded_file_url,
        "file_size": len(graded_content),
        "score": score,
        "total_score": total_score,
        "status": "completed",
        "course": course,
        "issue_count": len(issues),
        "issues": issues,
        "summary": summary,
        "review_details": review_details,
    }

    try:
        async with AsyncSessionLocal() as session:
            from sqlalchemy import select

            result = await session.execute(
                select(HomeworkReview).where(HomeworkReview.homework_id == homework_id)
            )
            existing = result.scalar_one_or_none()

            if existing:
                existing.review_id = review_id
                existing.original_filename = original_filename
                existing.graded_filename = graded_filename
                existing.graded_file_url = graded_file_url
                existing.file_size = len(graded_content)
                existing.score = score
                existing.total_score = total_score
                existing.status = "completed"
                existing.course = course
                existing.issue_count = len(issues)
                existing.issues_json = json.dumps(issues, ensure_ascii=False)
                existing.code_issues = issues
                existing.grading_model = grading_model
                existing.grading_time = datetime.utcnow()
                existing.original_content = extracted_text[:5000]
                existing.review_details = review_details
                existing.updated_at = datetime.utcnow()
                review_rec = existing
            else:
                review_rec = HomeworkReview(
                    review_id=review_id,
                    homework_id=homework_id,
                    student_id=student_id,
                    original_filename=original_filename,
                    graded_filename=graded_filename,
                    graded_file_url=graded_file_url,
                    file_size=len(graded_content),
                    score=score,
                    total_score=total_score,
                    status="completed",
                    course=course,
                    issue_count=len(issues),
                    issues_json=json.dumps(issues, ensure_ascii=False),
                    code_issues=issues,
                    grading_model=grading_model,
                    grading_time=datetime.utcnow(),
                    original_content=extracted_text[:5000],
                    review_details=review_details,
                )
                session.add(review_rec)

            await session.commit()
            await session.refresh(review_rec)
        payload = serialize_review_record(review_rec, source_type=source_type)
    except Exception:
        payload = normalize_review_result(raw_payload, source_type=source_type)

    return ResponseModel(
        code=200,
        message="AI批改完成",
        data=payload,
    )


@router.get("/list", response_model=ResponseModel)
async def list_reviews(
    student_id: str = Query(None),
    homework_id: str = Query(None),
    status: str = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """列出已批改的作业"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select, func
        query = select(HomeworkReview)
        count_q = select(func.count(HomeworkReview.id))

        conditions = []
        if student_id:
            conditions.append(HomeworkReview.student_id == student_id)
        if homework_id:
            conditions.append(HomeworkReview.homework_id == homework_id)
        if status:
            conditions.append(HomeworkReview.status == status)

        if conditions:
            query = query.where(*conditions)
            count_q = count_q.where(*conditions)

        total_res = await session.execute(count_q)
        total = total_res.scalar() or 0

        query = query.offset((page - 1) * page_size).limit(page_size).order_by(HomeworkReview.created_at.desc())
        res = await session.execute(query)
        reviews = res.scalars().all()

        items = [serialize_review_record(r) for r in reviews]

        return ResponseModel(
            code=200,
            message="查询成功",
            data={"items": items, "total": total, "page": page, "page_size": page_size}
        )


@router.get("/{review_id}/download")
async def download_review(review_id: str):
    """获取批改后文件的下载链接或直接下载"""
    import logging
    logger = logging.getLogger(__name__)

    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        result = await session.execute(
            select(HomeworkReview).where(HomeworkReview.review_id == review_id)
        )
        review = result.scalar_one_or_none()

        if not review:
            raise HTTPException(status_code=404, detail="批改记录不存在")

        if review.graded_file_url and review.graded_file_url.startswith("local://"):
            rel = review.graded_file_url[len("local://"):].lstrip("/")
            path = local_review_root() / rel
            if not path.is_file():
                raise HTTPException(status_code=404, detail="本地文件不存在")

            ext = path.suffix.lower()
            mime_types = {
                '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                '.doc': 'application/msword',
                '.pdf': 'application/pdf',
                '.png': 'image/png',
                '.jpg': 'image/jpeg',
                '.jpeg': 'image/jpeg',
            }
            media_type = mime_types.get(ext, 'application/octet-stream')

            from fastapi.responses import FileResponse
            return FileResponse(
                path,
                filename=review.graded_filename,
                media_type=media_type,
            )

        # 检查是否为图片批改结果
        graded_image = review.review_details and review.review_details.get("graded_image")

        # 如果是图片文件，直接从 MinIO 下载返回
        if graded_image:
            try:
                client = get_minio_client()
                object_name = f"{review.student_id}/{review.review_id}/{review.graded_filename}"
                response = client.get_object(BUCKET_REVIEW, object_name)
                file_content = response.read()
                response.close()
                response.release_conn()

                from starlette.responses import Response
                from urllib.parse import quote

                filename = review.graded_filename or "批改结果.png"
                headers = {
                    'Content-Disposition': f'attachment; filename="{quote(filename)}"; filename*=UTF-8\'\'{quote(filename)}',
                    'Content-Type': 'image/png',
                }
                return Response(
                    content=file_content,
                    media_type='image/png',
                    headers=headers
                )
            except Exception as e:
                logger.error(f"下载批改图片失败: {e}")
                raise HTTPException(status_code=500, detail=f"下载文件失败: {e}")

        # 从 MinIO 下载
        try:
            client = get_minio_client()
            object_name = f"{review.student_id}/{review.review_id}/{review.graded_filename}"
            response = client.get_object(BUCKET_REVIEW, object_name)
            file_content = response.read()
            response.close()
            response.release_conn()

            from starlette.responses import Response
            from urllib.parse import quote

            filename = review.graded_filename or "批改结果.docx"
            ext = os.path.splitext(filename)[1].lower()
            content_type = {
                ".pdf": "application/pdf",
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".doc": "application/msword",
                ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            }.get(ext, "application/octet-stream")
            headers = {
                'Content-Disposition': f'attachment; filename="{quote(filename)}"; filename*=UTF-8\'\'{quote(filename)}',
                'Content-Type': content_type,
            }
            return Response(
                content=file_content,
                media_type=content_type,
                headers=headers
            )
        except Exception as e:
            logger.error(f"下载批改文件失败: {e}")
            raise HTTPException(status_code=500, detail=f"下载文件失败: {e}")


@router.get("/{review_id}", response_model=ResponseModel)
async def get_review(review_id: str):
    """获取批改详情"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        result = await session.execute(
            select(HomeworkReview).where(HomeworkReview.review_id == review_id)
        )
        review = result.scalar_one_or_none()

        if not review:
            raise HTTPException(status_code=404, detail="批改记录不存在")

        return ResponseModel(
            code=200,
            message="查询成功",
            data=serialize_review_record(review)
        )


@router.delete("/{review_id}", response_model=ResponseModel)
async def delete_review(review_id: str):
    """删除批改记录"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select, delete
        result = await session.execute(
            select(HomeworkReview).where(HomeworkReview.review_id == review_id)
        )
        review = result.scalar_one_or_none()

        if not review:
            raise HTTPException(status_code=404, detail="批改记录不存在")

        # 删除 MinIO 文件
        client = get_minio_client()
        object_name = f"{review.student_id}/{review.review_id}/{review.graded_filename}"
        try:
            client.remove_object(BUCKET_REVIEW, object_name)
        except S3Error:
            pass

        await session.execute(
            delete(HomeworkReview).where(HomeworkReview.review_id == review_id)
        )
        await session.commit()

        return ResponseModel(code=200, message="删除成功")


# ============================================================
# Kimi 智能批改接口
# ============================================================

async def _run_review_pipeline_to_completion(homework_id: str) -> dict:
    async for event in _iterate_stream_review_pipeline(homework_id):
        if event.get("event") == "error":
            detail = event.get("data", {}).get("detail") or "review pipeline failed"
            raise RuntimeError(str(detail))
        if event.get("event") == "completed":
            return event.get("data") or {}
    raise RuntimeError("review pipeline completed without final payload")


@router.get("/ai-grade/{homework_id}", response_model=ResponseModel)
async def ai_grade_homework(homework_id: str):
    try:
        payload = await _run_review_pipeline_to_completion(homework_id)
        return ResponseModel(
            code=200,
            message="作业批改完成",
            data=payload,
        )
    except HTTPException:
        raise
    except Exception as e:
        return ResponseModel(
            code=500,
            message=f"智能批改失败：{str(e)}",
            data=None
        )


async def _iterate_stream_review_pipeline(homework_id: str):
    homework_rec, file_content = await _load_homework_review_source(homework_id)
    student_id = homework_rec.student_id
    original_filename = homework_rec.filename
    img_mime = detect_homework_image_mime(homework_rec.mime_type, original_filename)

    if img_mime:
        try:
            file_content, img_mime = normalize_homework_image_bytes(file_content)
        except Exception:
            pass

        yield {
            "event": "document_preprocessed",
            "data": {
                "homework_id": homework_id,
                "artifact_type": "image",
                "filename": original_filename,
            },
        }

        vision = await grade_homework_image_with_local_vlm(file_content, img_mime)
        if vision.get("error"):
            raise HTTPException(status_code=500, detail=vision.get("error"))

        image_width, image_height = _read_image_dimensions(file_content)
        question_regions = _build_image_question_regions(
            vision.get("marks") or [],
            vision.get("issues") or [],
            image_width,
            image_height,
        )
        vision["marks"] = question_regions
        runtime_status = _build_grading_runtime_status(vision)

        yield {
            "event": "layout_ready",
            "data": {
                "homework_id": homework_id,
                "artifact_type": "image",
                "runtime_status": runtime_status,
                "question_count": len(question_regions),
            },
        }
        yield {
            "event": "question_regions_ready",
            "data": {
                "homework_id": homework_id,
                "artifact_type": "image",
                "question_regions": question_regions,
                "answer_regions": [
                    {
                        "question_id": region.get("question_id"),
                        "page_index": region.get("page_index", 0),
                        "answer_bbox_px": region.get("answer_bbox_px"),
                        "answer_text_ocr": region.get("answer_text_ocr"),
                    }
                    for region in question_regions
                ],
            },
        }

        preview_url = None
        incremental_marks: List[dict] = []
        for region in question_regions:
            incremental_marks.append(region)
            yield {
                "event": "question_scored",
                "data": {
                    "question_id": region.get("question_id"),
                    "page_index": region.get("page_index", 0),
                    "question_bbox_px": region.get("question_bbox_px"),
                    "answer_bbox_px": region.get("answer_bbox_px"),
                    "correct": region.get("correct"),
                    "score": region.get("score"),
                    "reason": region.get("reason"),
                    "suggestion": region.get("suggestion"),
                    "grading_confidence": region.get("grading_confidence"),
                    "anchor_confidence": region.get("anchor_confidence"),
                },
            }
            if region.get("answer_bbox_px"):
                partial_overlay = draw_grade_marks_on_image(file_content, incremental_marks)
                preview_url = upload_review_artifact(
                    f"{student_id}/stream_preview/{homework_id}/latest.png",
                    partial_overlay,
                    "image/png",
                )
            yield {
                "event": "annotation_overlay_updated",
                "data": {
                    "question_id": region.get("question_id"),
                    "page_index": region.get("page_index", 0),
                    "question_bbox_px": region.get("question_bbox_px"),
                    "answer_bbox_px": region.get("answer_bbox_px"),
                    "overlay_preview_url": preview_url,
                },
            }

        score = float(vision.get("score", 100))
        total_score = float(vision.get("total_score", 100))
        summary = vision.get("summary") or f"得分 {score}/{total_score}"
        grading_source_label = "本地VLM+Kimi" if vision.get("kimi_assisted") and not vision.get("vision_fallback") else ("本地VLM" if not vision.get("vision_fallback") else "Kimi")
        base_name = original_filename.rsplit(".", 1)[0] if "." in original_filename else original_filename
        graded_filename = f"{base_name}_{grading_source_label}批改.png"
        graded_png = draw_grade_marks_on_image(file_content, question_regions)
        review_rec = await _save_image_review_record(
            homework_rec=homework_rec,
            homework_id=homework_id,
            original_filename=original_filename,
            graded_png=graded_png,
            graded_filename=graded_filename,
            marks=question_regions,
            issues=vision.get("issues") or [],
            summary=summary,
            score=score,
            total_score=total_score,
            vision=vision,
        )
        final_payload = serialize_review_record(review_rec, source_type="image")
        await apply_mastery_signals(
            student_id=student_id,
            signals=build_mastery_signals_from_review(final_payload),
            source_type="homework_review",
            source_id=final_payload.get("review_id"),
            course_id=_resolve_hw_course_name(homework_rec.course or ""),
        )
        await notify_dingtalk_homework_review_completed(final_payload, explicit_user_id=student_id)
        await _trigger_incremental_exercises(student_id, final_payload)
        yield {"event": "completed", "data": final_payload}
        return

    source_is_pdf = is_pdf_file(original_filename, file_content)
    # 提前检测 `docx` 是否残缺，例如缺少主文档 XML
    if not source_is_pdf and original_filename.lower().endswith((".docx", ".doc")):
        if not is_pdf_file(original_filename, file_content) and not _docx_has_main_document(file_content):
            # 继续尝试解析，可能实际是 `.doc` 格式；同时记录警告
            import logging as _logging
            _logging.getLogger(__name__).warning(
                "[DOCX-CHECK] %s 缺少 word/document.xml，可能是残缺文件", original_filename
            )
    code_text = await extract_review_source_text(file_content, original_filename)
    if not code_text.strip():
        raise HTTPException(status_code=400, detail="无法读取文档内容，文件可能已损坏或为空（缺少 word/document.xml），请重新上传有效的 doc/docx/pdf")
    is_legacy_doc = (not source_is_pdf) and code_text.startswith("[DOC_FORMAT]")
    if is_legacy_doc:
        code_text = code_text[len("[DOC_FORMAT]"):].strip()

    # ── 路径分叉：`docx/doc` 走整文批改，依赖 `anchor_snippet` 精准定位；`PDF` 走逐题批改 ──
    if not source_is_pdf:
        # ── `DOCX/DOC` 整文批改路径 ────────────────────────────────────────────
        yield {
            "event": "document_preprocessed",
            "data": {
                "homework_id": homework_id,
                "artifact_type": "document",
                "filename": original_filename,
                "page_count": 1,
            },
        }
        yield {
            "event": "layout_ready",
            "data": {
                "homework_id": homework_id,
                "artifact_type": "document",
                "page_count": 1,
                "question_count": 0,
                "runtime_status": {
                    "actual_backend": "kimi_fulltext_review",
                    "actual_device": "remote_api",
                    "actual_processor": "plain_text_fulltext",
                    "gpu_memory_used": "unknown",
                    "model_variant": "kimi-k2.5",
                    "kimi_assist_mode": "fulltext",
                    "vision_fallback": False,
                },
            },
        }

        if not _is_kimi_api_configured() and not _looks_like_excel_experiment_report(original_filename, homework_rec.course or "", code_text):
            raise HTTPException(status_code=503, detail="Kimi API not configured.")

        # 加载题目要求与评分依据，供批改阶段对照
        course = homework_rec.course or _infer_course_from_context(original_filename, code_text) or "通用"
        assignment_text = await _load_assignment_reference_text(course, original_filename)

        # ── 再次分叉：`Excel` 实验报告走静态规则 + Kimi 补充；`Java` 代码走 Kimi + 静态规则兜底 ──
        if _looks_like_excel_experiment_report(original_filename, course, code_text):
            # Excel 实验报告：以静态规则为主
            teacher_reference_records = _load_teacher_reference_records(course, original_filename)
            if not teacher_reference_records:
                repo_root = Path(__file__).resolve().parents[4]
                for candidate in [
                    repo_root / "output" / "case_batch_input_ascii" / "intro_excel_report.docx",
                    repo_root / "output" / "case_batch_outputs" / "02_intro_excel_report_docx.docx",
                ]:
                    if candidate.exists():
                        teacher_reference_records = _seed_teacher_reference_records(course, candidate)
                        if teacher_reference_records:
                            break
            static_result = grade_excel_report_against_assignment(
                code_text, assignment_text, teacher_reference_records=teacher_reference_records,
            )
            # Kimi 负责补充静态规则未覆盖的问题
            kimi_supplement = {}
            if _is_kimi_api_configured():
                kimi_supplement = await _review_text_document_with_kimi(code_text, course, assignment_text=assignment_text)
            # 合并结果：静态规则为主，Kimi 补充遗漏项
            static_issues = static_result.get("issues") or []
            kimi_extra_issues = kimi_supplement.get("issues") or []
            static_desc_set = {str(s.get("description", "")).lower()[:30] for s in static_issues}
            supplemental = [
                k for k in kimi_extra_issues
                if str(k.get("description", "")).lower()[:30] not in static_desc_set
                and not any(
                    str(s.get("description", "")).lower()[:20] in str(k.get("description", "")).lower()
                    for s in static_issues
                )
            ]
            issues = static_issues + supplemental
            score = float(static_result.get("score", 70))
            total_score = float(static_result.get("total_score", 100))
            summary = static_result.get("summary", "") + (f"（Kimi补充 {len(supplemental)} 条）" if supplemental else "")

        elif _looks_like_source_code(code_text):
            # Java 代码：Kimi 为主，静态规则负责兜底
            full_review = await _review_text_document_with_kimi(code_text, course, assignment_text=assignment_text)
            kimi_issues = full_review.get("issues") or []
            rule_result = grade_java_code(code_text)
            supplemental = [
                r for r in rule_result.get("issues", [])
                if not any(
                    (r.get("location", "") or "").lower() in str(k.get("location", "")).lower()
                    or (r.get("description", "") or "")[:15].lower() in str(k.get("description", "")).lower()
                    for k in kimi_issues
                )
            ]
            issues = kimi_issues + supplemental
            score_raw = full_review.get("score")
            score = float(score_raw) if score_raw is not None else 75.0
            total_score = float(full_review.get("total_score") or 100.0)
            summary = (full_review.get("summary") or f"共发现 {len(issues)} 个问题。") + (f"（规则引擎补充 {len(supplemental)} 条）" if supplemental else "")

        else:
            # 通用文档：仅使用 Kimi 批改
            full_review = await _review_text_document_with_kimi(code_text, course, assignment_text=assignment_text)
            issues = full_review.get("issues") or []
            score_raw = full_review.get("score")
            score = float(score_raw) if score_raw is not None else 75.0
            total_score = float(full_review.get("total_score") or 100.0)
            summary = full_review.get("summary") or f"共发现 {len(issues)} 个问题。"

        # 为每个问题项补充 `question_scored` 事件，驱动前端进度动画
        for i, issue in enumerate(issues):
            yield {
                "event": "question_scored",
                "data": {
                    "question_id": f"issue_{i}",
                    "page_index": issue.get("page", 0),
                    "question_bbox_px": None,
                    "answer_bbox_px": None,
                    "correct": False,
                    "score": 0.0,
                    "reason": issue.get("description") or issue.get("reason", ""),
                    "suggestion": issue.get("suggestion", ""),
                    "grading_confidence": 0.88,
                    "anchor_confidence": 0.9 if issue.get("anchor_snippet") else 0.0,
                },
            }

        marks: List[dict] = []
        review_id = f"kimi_review_{homework_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}"

        docx_source = file_content if not is_legacy_doc else _build_text_source_docx_bytes(original_filename, code_text)
        graded_content, graded_filename, _ = annotate_review_artifact(
            docx_source,
            original_filename,
            issues,
            course,
        )
        graded_file_url = upload_review_artifact(
            f"{student_id}/{review_id}/{graded_filename}",
            graded_content,
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )

        runtime_status = {
            "actual_backend": "kimi_fulltext_review",
            "actual_device": "remote_api",
            "actual_processor": "kimi_fulltext",
            "gpu_memory_used": "unknown",
            "model_variant": "kimi-k2.5",
            "kimi_assist_mode": "fulltext",
            "vision_fallback": False,
        }
        review_details_payload = {
            "summary": summary,
            "marks": marks,
            "runtime_status": runtime_status,
            "overlay_preview_url": None,
            "native_annotation_download_url": None,
            "burned_overlay_download_url": graded_file_url,
            "primary_grader": "kimi",
            "auxiliary_grader": None,
            "kimi_assisted": False,
            "kimi_assist_mode": "fulltext",
            "kimi_verdict": "fulltext_reviewed",
            "kimi_confidence": 0.88,
            "kimi_reasoning": summary,
            "agreement_with_local": 1.0,
            "final_decision_source": "kimi_fulltext_review",
            "grading_trace": {"fusion_strategy": "fulltext", "issue_count": len(issues)},
        }
        review_rec, _ = await _save_document_review_record(
            homework_rec=homework_rec,
            homework_id=homework_id,
            original_filename=original_filename,
            graded_content=graded_content,
            graded_filename=graded_filename,
            score=score,
            total_score=total_score,
            issues=issues,
            code_text=code_text,
            review_details_payload=review_details_payload,
            grading_model="kimi-ai",
            review_id=review_id,
            graded_file_url=graded_file_url,
        )
        final_payload = serialize_review_record(review_rec, source_type="document")
        await apply_mastery_signals(
            student_id=student_id,
            signals=build_mastery_signals_from_review(final_payload),
            source_type="homework_review",
            source_id=final_payload.get("review_id"),
            course_id=_resolve_hw_course_name(homework_rec.course or ""),
        )
        await notify_dingtalk_homework_review_completed(final_payload, explicit_user_id=student_id)
        yield {"event": "completed", "data": final_payload}
        return

    # ── `PDF` 逐题批改路径，保持现有处理流程不变 ─────────────────────────────────
    document_regions = build_document_question_regions(
        content=file_content if source_is_pdf else None,
        filename=original_filename,
        extracted_text=code_text,
    )
    question_regions = document_regions.get("question_regions") or []
    page_count = int(document_regions.get("page_count", 1) or 1)

    yield {
        "event": "document_preprocessed",
        "data": {
            "homework_id": homework_id,
            "artifact_type": "document",
            "filename": original_filename,
            "page_count": page_count,
        },
    }
    yield {
        "event": "layout_ready",
        "data": {
            "homework_id": homework_id,
            "artifact_type": "document",
            "page_count": page_count,
            "question_count": len(question_regions),
            "runtime_status": {
                "actual_backend": "document_understanding_v1",
                "actual_device": "cpu",
                "actual_processor": "pdf_text_blocks" if source_is_pdf else "plain_text_segmentation",
                "gpu_memory_used": "unknown",
                "model_variant": "question-region-v1",
                "kimi_assist_mode": getattr(settings, "KIMI_ASSIST_MODE", "low_conf_only"),
                "vision_fallback": False,
            },
        },
    }
    yield {
        "event": "question_regions_ready",
        "data": {
            "homework_id": homework_id,
            "artifact_type": "document",
            "page_count": page_count,
            "question_regions": question_regions,
            "answer_regions": [
                {
                    "question_id": region.get("question_id"),
                    "page_index": region.get("page_index", 0),
                    "answer_bbox_px": region.get("answer_bbox_px"),
                    "answer_text_ocr": region.get("answer_text_ocr"),
                }
                for region in question_regions
            ],
        },
    }

    if not _is_kimi_api_configured():
        raise HTTPException(
            status_code=503,
            detail="Document question grading requires Kimi API configuration.",
        )

    marks: List[dict] = []
    issues: List[dict] = []
    for region in question_regions:
        question_result = await _grade_document_question(region, homework_rec.course or "通用")
        question_result["question_number"] = question_result.get("question_number") or _question_number_from_region(question_result)
        marks.append(question_result)
        if question_result.get("correct") is False:
            issues.append(_issue_from_question_result(question_result))

        yield {
            "event": "question_scored",
            "data": {
                "question_id": question_result.get("question_id"),
                "page_index": question_result.get("page_index", 0),
                "question_bbox_px": question_result.get("question_bbox_px"),
                "answer_bbox_px": question_result.get("answer_bbox_px"),
                "correct": question_result.get("correct"),
                "score": question_result.get("score"),
                "reason": question_result.get("reason"),
                "suggestion": question_result.get("suggestion"),
                "grading_confidence": question_result.get("grading_confidence"),
                "anchor_confidence": question_result.get("anchor_confidence"),
            },
        }
        yield {"event": "annotation_overlay_updated", "data": _build_pdf_preview_payload(question_result)}

    total_questions = max(len(marks), 1)
    ratio_sum = 0.0
    correct_count = 0
    for mark in marks:
        try:
            ratio_sum += max(0.0, min(1.0, float(mark.get("score", 0.0))))
        except (TypeError, ValueError):
            ratio_sum += 1.0 if mark.get("correct") is True else 0.0
        if mark.get("correct") is True:
            correct_count += 1
    score = round(ratio_sum / total_questions * 100, 2)
    total_score = 100.0
    summary = f"共批改 {total_questions} 题，判定正确 {correct_count} 题。"

    runtime_status = {
        "actual_backend": "kimi_document_question_review",
        "actual_device": "remote_api",
        "actual_processor": "kimi_question_review",
        "gpu_memory_used": "unknown",
        "model_variant": settings.KIMI_MODEL,
        "kimi_assist_mode": getattr(settings, "KIMI_ASSIST_MODE", "low_conf_only"),
        "vision_fallback": False,
    }

    review_id = f"kimi_review_{homework_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    native_annotation_download_url = None
    burned_overlay_download_url = None
    overlay_preview_url = None
    if source_is_pdf:
        pdf_artifacts = build_pdf_review_artifacts(file_content, original_filename, issues)
        native_annotation_download_url = upload_review_artifact(
            f"{student_id}/{review_id}/{pdf_artifacts['native']['filename']}",
            pdf_artifacts["native"]["content"],
            pdf_artifacts["native"]["content_type"],
        )
        burned_overlay_download_url = upload_review_artifact(
            f"{student_id}/{review_id}/{pdf_artifacts['burned']['filename']}",
            pdf_artifacts["burned"]["content"],
            pdf_artifacts["burned"]["content_type"],
        )
        graded_content = pdf_artifacts["burned"]["content"]
        graded_filename = pdf_artifacts["burned"]["filename"]
        graded_file_url = burned_overlay_download_url
        overlay_preview_url = burned_overlay_download_url
    else:
        # `docx` 路径已在上方提前返回，这里理论上不应到达；保险起见仍生成空占位
        graded_content = file_content
        graded_filename = original_filename
        graded_file_url = ""

    review_details_payload = {
        "summary": summary,
        "marks": marks,
        "runtime_status": runtime_status,
        "overlay_preview_url": overlay_preview_url,
        "native_annotation_download_url": native_annotation_download_url,
        "burned_overlay_download_url": burned_overlay_download_url or graded_file_url,
        "primary_grader": "kimi",
        "auxiliary_grader": None,
        "kimi_assisted": False,
        "kimi_assist_mode": getattr(settings, "KIMI_ASSIST_MODE", "low_conf_only"),
        "kimi_verdict": "document_question_reviewed",
        "kimi_confidence": 0.88,
        "kimi_reasoning": summary,
        "agreement_with_local": 1.0,
        "final_decision_source": "kimi_document_question_review",
        "grading_trace": {
            "fusion_strategy": "document_question_streaming",
            "question_count": len(marks),
        },
    }
    review_rec, _ = await _save_document_review_record(
        homework_rec=homework_rec,
        homework_id=homework_id,
        original_filename=original_filename,
        graded_content=graded_content,
        graded_filename=graded_filename,
        score=score,
        total_score=total_score,
        issues=issues,
        code_text=code_text,
        review_details_payload=review_details_payload,
        grading_model="kimi-ai-pdf" if source_is_pdf else "kimi-ai",
        review_id=review_id,
        graded_file_url=graded_file_url,
    )
    final_payload = serialize_review_record(review_rec, source_type="document")
    await apply_mastery_signals(
        student_id=student_id,
        signals=build_mastery_signals_from_review(final_payload),
        source_type="homework_review",
        source_id=final_payload.get("review_id"),
        course_id=_resolve_hw_course_name(homework_rec.course or ""),
    )
    await notify_dingtalk_homework_review_completed(final_payload, explicit_user_id=student_id)
    await _trigger_incremental_exercises(student_id, final_payload)
    yield {"event": "completed", "data": final_payload}


# ── 后台批改任务状态表 ──────────────────────────────────────────────────────
# 键为 `homework_id`，值结构如下：
# { status, started_at, result, error }，其中 `status` 取值为 `"running"|"completed"|"failed"|"not_found"`
_BG_GRADE_TASKS: dict = {}


@router.post("/background-grade/{homework_id}", response_model=ResponseModel)
async def start_background_grade(homework_id: str):
    """
    在服务器后台启动批改任务（asyncio.create_task），不依赖浏览器连接。
    前端可切换页面后继续轮询 GET /background-grade/{homework_id}/status 查询状态。
    """
    import traceback as _traceback
    import logging as _logging
    _bg_logger = _logging.getLogger("homework_review.bg_grade")

    existing = _BG_GRADE_TASKS.get(homework_id, {})
    if existing.get("status") == "running":
        # 检测僵尸任务：运行超过 10 分钟视为已超时，允许重新启动
        started_at_str = existing.get("started_at", "")
        is_stale = False
        if started_at_str:
            try:
                started_dt = datetime.fromisoformat(started_at_str)
                age_seconds = (datetime.utcnow() - started_dt).total_seconds()
                if age_seconds > 3900:  # 超过 65 分钟（1小时+5分钟缓冲）
                    is_stale = True
                    _bg_logger.warning(
                        f"[BG-GRADE] 检测到僵尸任务 homework_id={homework_id}，"
                        f"已运行 {age_seconds:.0f}s，强制重启"
                    )
            except Exception:
                pass
        if not is_stale:
            return ResponseModel(
                code=200,
                message="批改已在后台进行中",
                data=existing,
            )

    task_record = {
        "status": "running",
        "homework_id": homework_id,
        "started_at": datetime.utcnow().isoformat(),
    }
    _BG_GRADE_TASKS[homework_id] = task_record
    _bg_logger.info(f"[BG-GRADE] 启动后台批改 homework_id={homework_id}")

    async def _run():
        _bg_logger.info(f"[BG-GRADE] _run() 开始执行 homework_id={homework_id}")
        try:
            result = await asyncio.wait_for(
                _run_review_pipeline_to_completion(homework_id),
                timeout=3600.0,  # 1 小时硬超时
            )
            _BG_GRADE_TASKS[homework_id] = {
                "status": "completed",
                "homework_id": homework_id,
                "started_at": task_record["started_at"],
                "completed_at": datetime.utcnow().isoformat(),
                "result": result,
            }
            _bg_logger.info(f"[BG-GRADE] 批改完成 homework_id={homework_id}")
        except asyncio.TimeoutError:
            _BG_GRADE_TASKS[homework_id] = {
                "status": "failed",
                "homework_id": homework_id,
                "started_at": task_record["started_at"],
                "completed_at": datetime.utcnow().isoformat(),
                "error": "批改超时（超过1小时），请重试",
            }
            _bg_logger.error(f"[BG-GRADE] 批改超时 homework_id={homework_id}")
        except Exception as exc:
            tb = _traceback.format_exc()
            _BG_GRADE_TASKS[homework_id] = {
                "status": "failed",
                "homework_id": homework_id,
                "started_at": task_record["started_at"],
                "completed_at": datetime.utcnow().isoformat(),
                "error": str(exc),
            }
            _bg_logger.error(
                f"[BG-GRADE] 批改失败 homework_id={homework_id}: {exc}\n{tb}"
            )

    asyncio.create_task(_run())

    return ResponseModel(
        code=200,
        message="批改已在后台启动，切换页面不会中断",
        data=task_record,
    )


@router.get("/background-grade/{homework_id}/status", response_model=ResponseModel)
async def get_background_grade_status(homework_id: str):
    """轮询后台批改状态。"""
    task = _BG_GRADE_TASKS.get(homework_id)
    if task is None:
        return ResponseModel(
            code=200,
            message="任务不存在",
            data={"status": "not_found", "homework_id": homework_id},
        )
    return ResponseModel(code=200, message="ok", data=task)


@router.post("/stream-grade/{homework_id}")
async def stream_grade_homework(homework_id: str):
    async def event_stream():
        yield ": homework-review-stream-start\n\n"
        try:
            async for event in _iterate_stream_review_pipeline(homework_id):
                yield format_homework_review_sse_event(event["event"], event["data"])
        except HTTPException as exc:
            yield format_homework_review_sse_event(
                "error",
                {
                    "homework_id": homework_id,
                    "status_code": exc.status_code,
                    "detail": exc.detail,
                },
            )
        except Exception as exc:
            yield format_homework_review_sse_event(
                "error",
                {
                    "homework_id": homework_id,
                    "status_code": 500,
                    "detail": str(exc),
                },
            )

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/reference/upload", response_model=ResponseModel)
async def upload_teacher_reference(
    course: str = Form(...),
    file: UploadFile = File(...),
):
    """教师上传参考答案 DOCX，索引到 RAG 知识库，供后续批改时检索。"""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")

    suffix = Path(file.filename).suffix.lower()
    if suffix not in {".docx", ".doc", ".pdf"}:
        raise HTTPException(status_code=400, detail="Only .docx / .doc / .pdf are supported")

    content = await file.read()

    # 先写入临时文件，再构建索引
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        if suffix in {".docx", ".doc"}:
            records = _seed_teacher_reference_records(course, tmp_path)
        else:
            # `PDF` 先执行 OCR 文本提取，再封装为单条参考记录
            extracted = await extract_pdf_text(content, file.filename)
            if not extracted.strip():
                extracted = await _ocr_pdf_reference_with_kimi(content)
            records = []
            if extracted.strip():
                from services.data.homework_review.reference_rag import save_reference_records, course_reference_filename
                reference_root = _reference_rag_root()
                reference_root.mkdir(parents=True, exist_ok=True)
                records = [{"paragraph": extracted, "comment": "", "keywords": []}]
                save_reference_records(records, reference_root / course_reference_filename(course))
    finally:
        tmp_path.unlink(missing_ok=True)

    return ResponseModel(
        code=200,
        message="参考答案上传成功",
        data={
            "course": course,
            "filename": file.filename,
            "record_count": len(records),
        },
    )
# ============================================================
# Qwen 批注质量过滤环节
# ============================================================

async def apply_qwen_annotation_filter(
    graded_content: bytes,
    original_filename: str,
    issues: List[dict],
    course: str,
    graded_filename: str,
) -> tuple:
    """在输出最终 docx 前，使用 Qwen 审查批注质量。

    参数：
        graded_content: 已添加批注的 docx 字节内容
        original_filename: 原始文件名
        issues: 批改问题列表
        course: 课程名称
        graded_filename: 批改后文件名
    
    返回：
        `(filtered_content, filtered_filename, filter_report)`
    """
    from services.data.homework_review.annotation_quality_filter import filter_docx_annotations
    from common.integration.qwen_client import QwenClient
    
    # 检查是否启用 Qwen 过滤
    if not os.environ.get("USE_QWEN_ANNOTATION_FILTER", "false").lower() == "true":
        return graded_content, graded_filename, None
    
    try:
        # 初始化 Qwen 客户端
        qwen_client = QwenClient()
        
        # 加载参考答案（如果有）
        reference_answer = ""
        try:
            ref_records = load_reference_records(_reference_rag_root() / course_reference_filename(course))
            if ref_records:
                reference_answer = "\n".join([r.get("paragraph", "") for r in ref_records])
        except Exception as e:
            print(f"[批注过滤] 加载参考答案失败: {e}")
        
        # 执行批注过滤
        result = await filter_docx_annotations(
            docx_bytes=graded_content,
            qwen_client=qwen_client,
            reference_answer=reference_answer,
        )
        
        filtered_content = result["filtered_docx_bytes"]
        
        # 更新文件名
        base = graded_filename.rsplit(".", 1)[0]
        ext = graded_filename.rsplit(".", 1)[1] if "." in graded_filename else "docx"
        filtered_filename = f"{base}_Qwen过滤.{ext}"
        
        # 生成过滤报告
        filter_report = {
            "original_annotation_count": result["original_count"],
            "filtered_annotation_count": result["filtered_count"],
            "removed_annotation_count": result["removed_count"],
            "review_results": result.get("review_results", []),
        }
        
        print(f"[批注过滤] 完成: {filter_report}")
        
        return filtered_content, filtered_filename, filter_report
        
    except Exception as e:
        print(f"[批注过滤] 失败: {e}，返回原始批注内容")
        return graded_content, graded_filename, None
