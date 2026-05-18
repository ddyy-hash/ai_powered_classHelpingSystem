from __future__ import annotations

from collections import defaultdict
from typing import Any

from sqlalchemy import case, func, select

from common.database.postgresql import AsyncSessionLocal
from services.adapt.gateway.chaoxing_store import (
    build_chaoxing_summary_from_snapshot,
    get_user_chaoxing_snapshot,
    get_user_chaoxing_status,
)
from services.base.auth.main import User
from services.data.homework.main import Homework
from services.data.homework_review.main import HomeworkReview
from services.intelligence.evaluate.main import EvaluationHistory, MasteryRecord
from services.intelligence.exercise.main import Exercise
from services.intelligence.warning.main import Warning


_EXCLUDED_STUDENT_ROLES = {"admin", "teacher"}
_STAGE_FIELDS = (
    "homework_count",
    "review_count",
    "exercise_count",
    "evaluation_count",
    "mastery_point_count",
    "warning_count",
)


def _empty_student_activity(student_id: str) -> dict[str, Any]:
    return {
        "student_id": student_id,
        "student_name": "",
        "role": "",
        "courses": set(),
        "homework_count": 0,
        "review_count": 0,
        "exercise_count": 0,
        "submitted_exercise_count": 0,
        "correct_exercise_count": 0,
        "evaluation_count": 0,
        "avg_score": 0.0,
        "mastery_point_count": 0,
        "avg_mastery": 0.0,
        "warning_count": 0,
        "latest_activity_at": "",
    }


def _normalize_text(value: Any) -> str:
    return str(value or "").strip()


def _normalize_course_key(value: Any) -> str:
    return _normalize_text(value)


def _safe_int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _safe_float(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _merge_latest_activity(current: str, incoming: Any) -> str:
    candidate = incoming.isoformat() if hasattr(incoming, "isoformat") else _normalize_text(incoming)
    if not candidate:
        return current
    return candidate if not current or candidate > current else current


def _stage_count(activity: dict[str, Any]) -> int:
    return sum(1 for field in _STAGE_FIELDS if _safe_int(activity.get(field)) > 0)


def _is_trackable_student(activity: dict[str, Any]) -> bool:
    role = _normalize_text(activity.get("role")).lower()
    if role in _EXCLUDED_STUDENT_ROLES:
        return False
    return any(_safe_int(activity.get(field)) > 0 for field in _STAGE_FIELDS)


def _build_student_display_name(student_id: str, student_name: str) -> str:
    label = _normalize_text(student_name)
    if label:
        return label
    normalized_id = _normalize_text(student_id)
    if not normalized_id:
        return "未命名学生"
    if len(normalized_id) <= 12 or "_" in normalized_id:
        return normalized_id
    return f"学生 {normalized_id[-6:]}"


def _has_closed_loop(activity: dict[str, Any], stage_count: int) -> bool:
    if stage_count < 2:
        return False
    has_feedback_or_diagnosis = any(
        _safe_int(activity.get(field)) > 0
        for field in ("evaluation_count", "review_count", "homework_count", "warning_count")
    )
    has_practice_or_mastery = any(
        _safe_int(activity.get(field)) > 0
        for field in ("exercise_count", "mastery_point_count")
    )
    return has_feedback_or_diagnosis and has_practice_or_mastery


def build_student_activity_summary(student_activity: dict[str, dict[str, Any]]) -> dict[str, Any]:
    tracked_students = [
        activity
        for activity in student_activity.values()
        if isinstance(activity, dict) and _is_trackable_student(activity)
    ]

    student_dimension = {
        "active_student_count": len(tracked_students),
        "exercise_student_count": sum(1 for item in tracked_students if _safe_int(item.get("exercise_count")) > 0),
        "homework_student_count": sum(1 for item in tracked_students if _safe_int(item.get("homework_count")) > 0),
        "review_student_count": sum(1 for item in tracked_students if _safe_int(item.get("review_count")) > 0),
        "evaluated_student_count": sum(1 for item in tracked_students if _safe_int(item.get("evaluation_count")) > 0),
        "mastery_student_count": sum(1 for item in tracked_students if _safe_int(item.get("mastery_point_count")) > 0),
        "warning_student_count": sum(1 for item in tracked_students if _safe_int(item.get("warning_count")) > 0),
    }

    teaching_loop = {
        "closed_loop_student_count": 0,
        "submitted_exercise_count": 0,
        "correct_exercise_count": 0,
        "evaluation_count": 0,
        "mastery_record_count": 0,
        "homework_count": 0,
        "review_count": 0,
        "warning_count": 0,
    }

    student_cases: list[dict[str, Any]] = []
    for item in tracked_students:
        current_stage_count = _stage_count(item)
        closed_loop = _has_closed_loop(item, current_stage_count)
        teaching_loop["closed_loop_student_count"] += int(closed_loop)
        teaching_loop["submitted_exercise_count"] += _safe_int(item.get("submitted_exercise_count"))
        teaching_loop["correct_exercise_count"] += _safe_int(item.get("correct_exercise_count"))
        teaching_loop["evaluation_count"] += _safe_int(item.get("evaluation_count"))
        teaching_loop["mastery_record_count"] += _safe_int(item.get("mastery_point_count"))
        teaching_loop["homework_count"] += _safe_int(item.get("homework_count"))
        teaching_loop["review_count"] += _safe_int(item.get("review_count"))
        teaching_loop["warning_count"] += _safe_int(item.get("warning_count"))

        avg_score = round(_safe_float(item.get("avg_score")), 1)
        avg_mastery = round(_safe_float(item.get("avg_mastery")) * 100, 1) if item.get("avg_mastery") else 0.0
        ready_for_intervention = bool(
            _safe_int(item.get("warning_count")) > 0
            or (item.get("avg_mastery") and _safe_float(item.get("avg_mastery")) < 0.7)
            or (item.get("avg_score") and _safe_float(item.get("avg_score")) < 75)
        )
        courses = sorted({_normalize_course_key(course) for course in item.get("courses", set()) if _normalize_course_key(course)})
        student_cases.append(
            {
                "student_id": _normalize_text(item.get("student_id")),
                "student_name": _build_student_display_name(
                    _normalize_text(item.get("student_id")),
                    _normalize_text(item.get("student_name")),
                ),
                "courses_label": " / ".join(courses) if courses else "未关联课程",
                "stage_count": current_stage_count,
                "exercise_count": _safe_int(item.get("exercise_count")),
                "submitted_exercise_count": _safe_int(item.get("submitted_exercise_count")),
                "correct_exercise_count": _safe_int(item.get("correct_exercise_count")),
                "evaluation_count": _safe_int(item.get("evaluation_count")),
                "mastery_point_count": _safe_int(item.get("mastery_point_count")),
                "warning_count": _safe_int(item.get("warning_count")),
                "homework_count": _safe_int(item.get("homework_count")),
                "review_count": _safe_int(item.get("review_count")),
                "avg_score": avg_score,
                "avg_mastery_percent": avg_mastery,
                "latest_activity_at": _normalize_text(item.get("latest_activity_at")),
                "ready_for_intervention": ready_for_intervention,
            }
        )

    student_cases.sort(
        key=lambda item: (
            -item["stage_count"],
            -item["submitted_exercise_count"],
            -item["exercise_count"],
            -item["evaluation_count"],
            item["student_id"],
        )
    )

    return {
        "student_dimension": student_dimension,
        "teaching_loop": teaching_loop,
        "student_cases": student_cases[:6],
    }


async def _count_rows(model: Any) -> int:
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(func.count()).select_from(model))
        return int(result.scalar() or 0)


async def _aggregate_course_metrics() -> dict[str, dict[str, Any]]:
    metrics: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "homework_count": 0,
            "review_count": 0,
            "warning_count": 0,
            "exercise_count": 0,
            "exercise_correct_count": 0,
            "submitted_exercise_count": 0,
            "_student_ids": set(),
        }
    )

    async with AsyncSessionLocal() as session:
        homework_rows = await session.execute(
            select(Homework.course, func.count(Homework.id)).group_by(Homework.course)
        )
        for course_name, count in homework_rows.fetchall():
            course_key = _normalize_course_key(course_name)
            if course_key:
                metrics[course_key]["homework_count"] = _safe_int(count)

        review_rows = await session.execute(
            select(HomeworkReview.course, func.count(HomeworkReview.id)).group_by(HomeworkReview.course)
        )
        for course_name, count in review_rows.fetchall():
            course_key = _normalize_course_key(course_name)
            if course_key:
                metrics[course_key]["review_count"] = _safe_int(count)

        exercise_rows = await session.execute(
            select(
                Exercise.course_name,
                func.count(Exercise.id),
                func.sum(case((Exercise.is_correct == 1, 1), else_=0)),
                func.sum(case((Exercise.is_submitted == 1, 1), else_=0)),
            ).group_by(Exercise.course_name)
        )
        for course_name, count, correct_count, submitted_count in exercise_rows.fetchall():
            course_key = _normalize_course_key(course_name)
            if course_key:
                metrics[course_key]["exercise_count"] = _safe_int(count)
                metrics[course_key]["exercise_correct_count"] = _safe_int(correct_count)
                metrics[course_key]["submitted_exercise_count"] = _safe_int(submitted_count)

        course_student_sources = [
            select(Homework.course, Homework.student_id).distinct(),
            select(HomeworkReview.course, HomeworkReview.student_id).distinct(),
            select(Exercise.course_name, Exercise.student_id).distinct(),
        ]
        for statement in course_student_sources:
            result = await session.execute(statement)
            for course_name, student_id in result.fetchall():
                course_key = _normalize_course_key(course_name)
                student_key = _normalize_text(student_id)
                if course_key and student_key:
                    metrics[course_key]["_student_ids"].add(student_key)

    normalized_metrics: dict[str, dict[str, Any]] = {}
    for course_key, payload in metrics.items():
        normalized_metrics[course_key] = {
            "homework_count": _safe_int(payload.get("homework_count")),
            "review_count": _safe_int(payload.get("review_count")),
            "warning_count": _safe_int(payload.get("warning_count")),
            "exercise_count": _safe_int(payload.get("exercise_count")),
            "exercise_correct_count": _safe_int(payload.get("exercise_correct_count")),
            "submitted_exercise_count": _safe_int(payload.get("submitted_exercise_count")),
            "active_student_count": len(payload.get("_student_ids", set())),
        }
    return normalized_metrics


async def _load_student_activity() -> dict[str, dict[str, Any]]:
    async with AsyncSessionLocal() as session:
        user_directory: dict[str, dict[str, str]] = {}
        users_result = await session.execute(select(User.id, User.username, User.role))
        for user_id, username, role in users_result.fetchall():
            entry = {"student_name": _normalize_text(username), "role": _normalize_text(role)}
            user_directory[_normalize_text(user_id)] = entry
            if _normalize_text(username):
                user_directory[_normalize_text(username)] = entry

        activity: dict[str, dict[str, Any]] = {}

        def ensure_student(student_id: Any, student_name: str = "") -> dict[str, Any]:
            student_key = _normalize_text(student_id)
            if not student_key:
                return {}
            record = activity.setdefault(student_key, _empty_student_activity(student_key))
            directory_entry = user_directory.get(student_key, {})
            if not record["student_name"]:
                record["student_name"] = _normalize_text(student_name) or directory_entry.get("student_name", "")
            if not record["role"]:
                record["role"] = directory_entry.get("role", "") or "student"
            return record

        homework_rows = await session.execute(
            select(
                Homework.student_id,
                Homework.course,
                func.count(Homework.id),
                func.max(Homework.created_at),
            ).group_by(Homework.student_id, Homework.course)
        )
        for student_id, course_name, count, latest_at in homework_rows.fetchall():
            record = ensure_student(student_id)
            if not record:
                continue
            course_key = _normalize_course_key(course_name)
            if course_key:
                record["courses"].add(course_key)
            record["homework_count"] += _safe_int(count)
            record["latest_activity_at"] = _merge_latest_activity(record["latest_activity_at"], latest_at)

        review_rows = await session.execute(
            select(
                HomeworkReview.student_id,
                HomeworkReview.course,
                func.count(HomeworkReview.id),
                func.max(HomeworkReview.created_at),
            ).group_by(HomeworkReview.student_id, HomeworkReview.course)
        )
        for student_id, course_name, count, latest_at in review_rows.fetchall():
            record = ensure_student(student_id)
            if not record:
                continue
            course_key = _normalize_course_key(course_name)
            if course_key:
                record["courses"].add(course_key)
            record["review_count"] += _safe_int(count)
            record["latest_activity_at"] = _merge_latest_activity(record["latest_activity_at"], latest_at)

        exercise_rows = await session.execute(
            select(
                Exercise.student_id,
                Exercise.course_name,
                func.count(Exercise.id),
                func.sum(case((Exercise.is_submitted == 1, 1), else_=0)),
                func.sum(case((Exercise.is_correct == 1, 1), else_=0)),
                func.max(func.coalesce(Exercise.submitted_at, Exercise.created_at)),
            ).group_by(Exercise.student_id, Exercise.course_name)
        )
        for student_id, course_name, count, submitted_count, correct_count, latest_at in exercise_rows.fetchall():
            record = ensure_student(student_id)
            if not record:
                continue
            course_key = _normalize_course_key(course_name)
            if course_key:
                record["courses"].add(course_key)
            record["exercise_count"] += _safe_int(count)
            record["submitted_exercise_count"] += _safe_int(submitted_count)
            record["correct_exercise_count"] += _safe_int(correct_count)
            record["latest_activity_at"] = _merge_latest_activity(record["latest_activity_at"], latest_at)

        evaluation_rows = await session.execute(
            select(
                EvaluationHistory.student_id,
                func.count(EvaluationHistory.id),
                func.avg(EvaluationHistory.score),
                func.max(EvaluationHistory.created_at),
            ).group_by(EvaluationHistory.student_id)
        )
        for student_id, count, avg_score, latest_at in evaluation_rows.fetchall():
            record = ensure_student(student_id)
            if not record:
                continue
            record["evaluation_count"] += _safe_int(count)
            record["avg_score"] = round(_safe_float(avg_score), 1)
            record["latest_activity_at"] = _merge_latest_activity(record["latest_activity_at"], latest_at)

        mastery_rows = await session.execute(
            select(
                MasteryRecord.student_id,
                func.count(MasteryRecord.id),
                func.avg(MasteryRecord.mastery_level),
                func.max(MasteryRecord.updated_at),
            ).group_by(MasteryRecord.student_id)
        )
        for student_id, count, avg_mastery, latest_at in mastery_rows.fetchall():
            record = ensure_student(student_id)
            if not record:
                continue
            record["mastery_point_count"] += _safe_int(count)
            record["avg_mastery"] = _safe_float(avg_mastery)
            record["latest_activity_at"] = _merge_latest_activity(record["latest_activity_at"], latest_at)

        warning_rows = await session.execute(
            select(
                Warning.student_id,
                func.max(Warning.student_name),
                func.count(Warning.id),
                func.max(Warning.created_at),
            ).group_by(Warning.student_id)
        )
        for student_id, student_name, count, latest_at in warning_rows.fetchall():
            record = ensure_student(student_id, _normalize_text(student_name))
            if not record:
                continue
            record["warning_count"] += _safe_int(count)
            record["latest_activity_at"] = _merge_latest_activity(record["latest_activity_at"], latest_at)

    return activity


async def build_application_showcase_payload() -> dict[str, Any]:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(User).where(User.role.in_(["teacher", "admin"])).order_by(User.created_at.asc())
        )
        teachers = result.scalars().all()

    course_metrics = await _aggregate_course_metrics()
    student_activity = await _load_student_activity()
    student_activity_summary = build_student_activity_summary(student_activity)

    courses: list[dict[str, Any]] = []
    teacher_names: set[str] = set()
    class_names: set[str] = set()
    student_total = 0

    for teacher in teachers:
        summary = build_chaoxing_summary_from_snapshot(
            get_user_chaoxing_snapshot(str(teacher.id)),
            get_user_chaoxing_status(str(teacher.id)),
        )
        teacher_name = summary["account_name"] or teacher.username
        teacher_names.add(teacher_name)

        for course in summary["courses"]:
            course_key = _normalize_course_key(course.get("course_name"))
            metrics = course_metrics.get(course_key, {})
            class_name = _normalize_text(course.get("class_name"))
            if class_name:
                class_names.add(class_name)
            student_total += _safe_int(course.get("student_count"))
            exercise_count = _safe_int(metrics.get("exercise_count"))
            exercise_correct_count = _safe_int(metrics.get("exercise_correct_count"))
            courses.append(
                {
                    "teacher_name": teacher_name,
                    "course_name": course_key,
                    "class_name": class_name,
                    "student_count": _safe_int(course.get("student_count")),
                    "active_student_count": _safe_int(metrics.get("active_student_count")),
                    "homework_count": _safe_int(metrics.get("homework_count")),
                    "review_count": _safe_int(metrics.get("review_count")),
                    "warning_count": _safe_int(metrics.get("warning_count")),
                    "exercise_count": exercise_count,
                    "submitted_exercise_count": _safe_int(metrics.get("submitted_exercise_count")),
                    "exercise_correct_rate": round(exercise_correct_count / exercise_count * 100, 1) if exercise_count else 0.0,
                    "chaoxing_connected": bool(summary["connected"]),
                    "last_sync_at": summary["last_sync_at"] or summary["updated_at"],
                    "course_url": course.get("course_url", ""),
                }
            )

    courses.sort(
        key=lambda item: (
            -(item["homework_count"] + item["review_count"] + item["exercise_count"]),
            item["course_name"],
        )
    )

    overview = {
        "teacher_count": len(teacher_names) or len(teachers),
        "course_count": len(courses),
        "class_count": len(class_names),
        "student_count": student_total,
        "active_student_count": student_activity_summary["student_dimension"]["active_student_count"],
        "closed_loop_student_count": student_activity_summary["teaching_loop"]["closed_loop_student_count"],
        "homework_count": await _count_rows(Homework),
        "review_count": await _count_rows(HomeworkReview),
        "warning_count": await _count_rows(Warning),
        "exercise_count": await _count_rows(Exercise),
    }

    return {
        "overview": overview,
        "student_dimension": student_activity_summary["student_dimension"],
        "teaching_loop": student_activity_summary["teaching_loop"],
        "student_cases": student_activity_summary["student_cases"],
        "courses": courses,
    }
