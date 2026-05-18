"""DingTalk group to course auto-import pipeline."""
from __future__ import annotations

import re
import uuid
from datetime import datetime, UTC
from typing import Any

import httpx

from services.adapt.gateway.dingtalk_app import fetch_app_access_token

_SUBJECT_KEYWORDS: list[tuple[str, str]] = [
    (r"python|Python|PYTHON", "Python程序设计"),
    (r"java|Java|JAVA|面向对象", "Java程序设计"),
    (r"c\+\+|C\+\+|cpp|CPP", "C++程序设计"),
    (r"数据结构|data.?struct", "数据结构"),
    (r"算法|algorithm", "算法设计与分析"),
    (r"操作系统", "操作系统"),
    (r"计算机网络|网络", "计算机网络"),
    (r"数据库|database|mysql|sql", "数据库原理"),
    (r"机器学习|machine.?learn", "机器学习"),
    (r"深度学习|deep.?learn|神经网络", "深度学习"),
    (r"高数|高等数学|微积分|数学分析", "高等数学"),
    (r"线性代数", "线性代数"),
    (r"概率论|统计学", "概率论与数理统计"),
    (r"大学物理|物理", "大学物理"),
    (r"软件工程", "软件工程"),
    (r"编译原理", "编译原理"),
    (r"离散数学", "离散数学"),
    (r"计算机组成|组成原理", "计算机组成原理"),
    (r"人工智能", "人工智能"),
    (r"前端|web开发|html|css|javascript|vue|react", "Web开发"),
]

_SEMESTER_RE = re.compile(
    r"(\d{4})[\-年](\d{2,4})[^\d]*([一二12])[^\d]*[期季学]?",
    re.IGNORECASE,
)


def extract_subject_from_group_name(group_name: str) -> dict[str, str | None]:
    subject = None
    for pattern, canonical in _SUBJECT_KEYWORDS:
        if re.search(pattern, group_name, re.IGNORECASE):
            subject = canonical
            break
    semester: str | None = None
    m = _SEMESTER_RE.search(group_name)
    if m:
        year1, year2, term = m.group(1), m.group(2), m.group(3)
        term_cn = "第一学期" if term in ("1", "一") else "第二学期"
        semester = f"{year1}-{year2}学年{term_cn}"
    if semester is None:
        now = datetime.now(UTC)
        half = "第一学期" if now.month <= 7 else "第二学期"
        semester = f"{now.year}年{half}"
    return {"subject": subject, "semester": semester, "raw_name": group_name}


async def fetch_dingtalk_org_groups(
    *, app_key: str, app_secret: str, size: int = 50
) -> list[dict[str, Any]]:
    """Fetch org managed group chats via enterprise app token."""
    access_token = await fetch_app_access_token(app_key=app_key, app_secret=app_secret)
    groups: list[dict[str, Any]] = []
    cursor = 0
    async with httpx.AsyncClient(timeout=30.0) as client:
        while True:
            resp = await client.post(
                "https://oapi.dingtalk.com/topapi/im/chat/scenegroup/lists",
                params={"access_token": access_token},
                json={"size": min(size, 50), "cursor": cursor},
            )
            resp.raise_for_status()
            payload = resp.json()
            if payload.get("errcode", 0) != 0:
                break
            result = payload.get("result") or {}
            items = result.get("list") or []
            groups.extend(items)
            if not result.get("has_more") or not items:
                break
            cursor = result.get("next_cursor", cursor + len(items))
    return groups


async def fetch_dingtalk_group_members(
    *, app_key: str, app_secret: str, chat_id: str, size: int = 100
) -> list[dict[str, Any]]:
    """Fetch members of a specific group chat."""
    access_token = await fetch_app_access_token(app_key=app_key, app_secret=app_secret)
    members: list[dict[str, Any]] = []
    cursor = 0
    async with httpx.AsyncClient(timeout=30.0) as client:
        while True:
            resp = await client.post(
                "https://oapi.dingtalk.com/topapi/im/chat/scenegroup/member/list",
                params={"access_token": access_token},
                json={"open_conversation_id": chat_id, "size": min(size, 100), "cursor": cursor},
            )
            resp.raise_for_status()
            payload = resp.json()
            if payload.get("errcode", 0) != 0:
                break
            result = payload.get("result") or {}
            items = result.get("members") or []
            members.extend(items)
            if not result.get("has_more") or not items:
                break
            cursor = result.get("next_cursor", cursor + len(items))
    return members


async def import_courses_from_dingtalk_groups(
    *,
    app_key: str,
    app_secret: str,
    session,
    created_by: str,
    import_members: bool = True,
) -> dict[str, Any]:
    """Main pipeline: fetch groups, extract subject, upsert classes."""
    from sqlalchemy import text

    groups = await fetch_dingtalk_org_groups(app_key=app_key, app_secret=app_secret)
    created_classes: list[dict] = []
    updated_classes: list[dict] = []
    skipped: list[dict] = []
    errors: list[dict] = []

    for group in groups:
        chat_id = group.get("openConversationId") or group.get("chat_id") or ""
        group_name = group.get("title") or group.get("name") or ""
        if not group_name:
            continue
        meta = extract_subject_from_group_name(group_name)
        subject = meta["subject"]
        if not subject:
            skipped.append({"name": group_name, "reason": "no_subject_detected"})
            continue
        try:
            existing = await session.execute(
                text("SELECT class_id, class_name FROM classes WHERE dingtalk_chat_id = :chat_id LIMIT 1"),
                {"chat_id": chat_id},
            )
            row = existing.fetchone()
            if row:
                await session.execute(
                    text(
                        "UPDATE classes SET subject = :subject, semester = :semester, "
                        "updated_at = now() WHERE class_id = :class_id"
                    ),
                    {"subject": subject, "semester": meta["semester"], "class_id": row[0]},
                )
                updated_classes.append({"class_id": row[0], "name": group_name, "subject": subject})
            else:
                class_id = f"cls_dt_{uuid.uuid4().hex[:8]}"
                await session.execute(
                    text(
                        "INSERT INTO classes "
                        "(class_id, class_name, teacher_id, teacher_name, subject, semester, "
                        " description, dingtalk_chat_id, created_by) "
                        "VALUES "
                        "(:class_id, :class_name, :teacher_id, :teacher_name, :subject, :semester, "
                        " :description, :chat_id, :created_by)"
                    ),
                    {
                        "class_id": class_id,
                        "class_name": group_name,
                        "teacher_id": created_by,
                        "teacher_name": created_by,
                        "subject": subject,
                        "semester": meta["semester"],
                        "description": f"从钉钉群自动导入: {group_name}",
                        "chat_id": chat_id,
                        "created_by": created_by,
                    },
                )
                created_classes.append({"class_id": class_id, "name": group_name, "subject": subject})
                if import_members and chat_id:
                    try:
                        members = await fetch_dingtalk_group_members(
                            app_key=app_key, app_secret=app_secret, chat_id=chat_id
                        )
                        for m in members:
                            userid = m.get("userid") or m.get("userId") or ""
                            nick = m.get("nick") or m.get("name") or userid
                            if not userid:
                                continue
                            await session.execute(
                                text(
                                    "INSERT INTO class_students (class_id, student_id, student_name) "
                                    "VALUES (:cid, :sid, :name) "
                                    "ON CONFLICT (class_id, student_id) DO NOTHING"
                                ),
                                {"cid": class_id, "sid": userid, "name": nick},
                            )
                    except Exception:
                        pass
        except Exception as e:
            errors.append({"name": group_name, "error": str(e)})

    await session.commit()

    return {
        "total_groups": len(groups),
        "created": len(created_classes),
        "updated": len(updated_classes),
        "skipped": len(skipped),
        "errors": len(errors),
        "created_classes": created_classes,
        "updated_classes": updated_classes,
        "skipped_groups": skipped,
        "error_details": errors,
    }
