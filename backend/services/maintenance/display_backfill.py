from __future__ import annotations

from typing import Any, Dict

from sqlalchemy import select

from common.database.postgresql import AsyncSessionLocal
from services.intelligence.warning.presentation import (
    normalize_warning_description,
    normalize_warning_student_name,
)
from services.knowledge.rag.filenames import filename_needs_repair, normalize_rag_filename


def normalize_rag_doc_metadata(doc_metadata: Dict[str, Any] | None, course_id: str = "") -> Dict[str, Any]:
    metadata = dict(doc_metadata or {})
    raw_filename = metadata.get("raw_filename") or metadata.get("filename") or ""
    normalized_filename = normalize_rag_filename(raw_filename, fallback_key=f"{course_id}:{raw_filename}")

    metadata["filename"] = normalized_filename
    if raw_filename:
        metadata["raw_filename"] = raw_filename
    if course_id and "course_id" not in metadata:
        metadata["course_id"] = course_id
    return metadata


def normalize_warning_record(
    student_id: str,
    student_name: str | None,
    trigger: str | None,
    description: str | None,
) -> Dict[str, str]:
    normalized_student = normalize_warning_student_name(student_name, student_id)
    normalized_trigger = (trigger or "").strip() or "学习风险"
    normalized_description = normalize_warning_description(normalized_student, normalized_trigger, description)

    return {
        "student_name": normalized_student,
        "trigger": normalized_trigger,
        "description": normalized_description,
    }


def normalize_homework_record(course: str | None, note: str | None) -> Dict[str, str | None]:
    normalized_course = course
    normalized_note = note

    if isinstance(normalized_course, str) and normalized_course.startswith("Java") and "?" in normalized_course:
        normalized_course = "Java面向对象程序设计"

    if isinstance(normalized_note, str) and "VLM" in normalized_note and "?" in normalized_note:
        normalized_note = "真实作业图片本地VLM闭环验收"

    return {
        "course": normalized_course,
        "note": normalized_note,
    }


async def backfill_rag_display_fields() -> int:
    from services.knowledge.rag.main import RAGDocument

    updated = 0
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(RAGDocument))
        documents = result.scalars().all()

        for document in documents:
            metadata = dict(document.doc_metadata or {})
            filename = metadata.get("filename")
            raw_filename = metadata.get("raw_filename")

            if not filename_needs_repair(filename) and raw_filename:
                continue
            if not filename and not raw_filename:
                continue

            normalized = normalize_rag_doc_metadata(metadata, course_id=document.course_id or "")
            if normalized != metadata:
                document.doc_metadata = normalized
                updated += 1

        if updated:
            await session.commit()

    return updated


async def backfill_warning_display_fields() -> int:
    from services.intelligence.warning.main import Warning

    updated = 0
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Warning))
        warnings = result.scalars().all()

        for warning in warnings:
            normalized = normalize_warning_record(
                student_id=warning.student_id,
                student_name=warning.student_name,
                trigger=warning.trigger_reason,
                description=warning.description,
            )

            changed = False
            if warning.student_name != normalized["student_name"]:
                warning.student_name = normalized["student_name"]
                changed = True
            if warning.trigger_reason != normalized["trigger"]:
                warning.trigger_reason = normalized["trigger"]
                changed = True
            if warning.description != normalized["description"]:
                warning.description = normalized["description"]
                changed = True

            if changed:
                updated += 1

        if updated:
            await session.commit()

    return updated


async def backfill_homework_display_fields() -> int:
    from services.data.homework.main import Homework
    from services.data.homework_review.main import HomeworkReview

    updated = 0
    async with AsyncSessionLocal() as session:
        homework_rows = (await session.execute(select(Homework))).scalars().all()
        for homework in homework_rows:
            normalized = normalize_homework_record(homework.course, homework.note)
            changed = False
            if homework.course != normalized["course"]:
                homework.course = normalized["course"]
                changed = True
            if homework.note != normalized["note"]:
                homework.note = normalized["note"]
                changed = True
            if changed:
                updated += 1

        review_rows = (await session.execute(select(HomeworkReview))).scalars().all()
        for review in review_rows:
            normalized = normalize_homework_record(review.course, None)
            if review.course != normalized["course"]:
                review.course = normalized["course"]
                updated += 1

        if updated:
            await session.commit()

    return updated


async def run_display_backfill() -> Dict[str, int]:
    rag_documents = await backfill_rag_display_fields()
    warnings = await backfill_warning_display_fields()
    homework = await backfill_homework_display_fields()
    return {
        "rag_documents": rag_documents,
        "warnings": warnings,
        "homework": homework,
    }
