from __future__ import annotations

import re
from typing import Any, Dict


_CORRUPTED_TEXT_PATTERN = re.compile(r"\?{2,}|\ufffd")
_UUID_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


def is_corrupted_display_text(value: str | None) -> bool:
    if not value:
        return False
    return bool(_CORRUPTED_TEXT_PATTERN.search(value))


def normalize_warning_student_name(student_name: str | None, student_id: str | None) -> str:
    candidate = (student_name or "").strip()
    fallback_id = (student_id or "").strip()
    value = candidate or fallback_id

    if _UUID_PATTERN.fullmatch(value):
        return f"学生{value[-4:]}"

    if is_corrupted_display_text(value) and fallback_id:
        return f"学生{fallback_id[-4:]}"

    return value or "学生"


def normalize_warning_description(
    student_name: str,
    trigger: str | None,
    description: str | None,
) -> str:
    normalized_trigger = (trigger or "").strip() or "学习风险"
    normalized_description = (description or "").strip()

    if normalized_description and not is_corrupted_display_text(normalized_description):
        return normalized_description

    return f"{student_name}近期在“{normalized_trigger}”相关内容上需要重点关注。"


def normalize_warning_payload(item: Dict[str, Any]) -> Dict[str, Any]:
    student = normalize_warning_student_name(item.get("student"), item.get("student_id"))
    trigger = (item.get("trigger") or "").strip() or "学习风险"

    normalized = dict(item)
    normalized["student"] = student
    normalized["description"] = normalize_warning_description(student, trigger, item.get("description"))
    normalized["trigger"] = trigger
    return normalized
