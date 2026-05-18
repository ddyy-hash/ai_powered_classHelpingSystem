from __future__ import annotations

from pathlib import Path
from typing import Any

from services.adapt.gateway.dingtalk import send_dingtalk_robot_message
from services.adapt.gateway.logs import append_delivery_log, list_delivery_logs
from services.adapt.gateway.retry import run_with_retry
from services.adapt.gateway.state import platform_configs
from services.adapt.gateway.user_bindings import resolve_dingtalk_runtime_config
from services.adapt.gateway.templates import render_dingtalk_template
from services.base.model_credentials.runtime import get_request_user_id
from common.core.config import settings


DINGTALK_LOG_FILE = Path(__file__).resolve().parent / "data" / "dingtalk_delivery_logs.json"


def _get_enabled_dingtalk_robot_config(explicit_user_id: str | None = None) -> dict[str, Any] | None:
    # 优先使用显式传入的 user_id（后台任务无 request context 时必传）
    request_user_id = explicit_user_id or get_request_user_id()
    config = resolve_dingtalk_runtime_config(request_user_id)
    if not config:
        return None
    if not config.get("enabled", True):
        return None
    if (config.get("mode") or "robot") != "robot":
        return None
    if not config.get("webhook_url"):
        return None
    return config


def _event_enabled(config: dict[str, Any], event_name: str) -> bool:
    events = config.get("notification_events") or []
    return event_name in events if events else False


async def deliver_dingtalk_event(
    event_type: str,
    context: dict[str, Any],
    *,
    config: dict[str, Any],
    user_id: str | None = None,
    extra_log_fields: dict[str, Any] | None = None,
    delivery_options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    template = render_dingtalk_template(event_type, config.get("message_templates") or {}, context)

    options = delivery_options or {}

    async def _attempt_send():
        result = await send_dingtalk_robot_message(
            webhook_url=config["webhook_url"],
            sign_secret=config.get("sign_secret"),
            keyword=config.get("keyword"),
            title=template["title"],
            text=template["text"],
            message_type=options.get("message_type", "markdown"),
            action_card=options.get("action_card"),
        )
        if not result["success"]:
            raise RuntimeError(result.get("errmsg") or "dingtalk send failed")
        return result

    retry_policy = config.get("retry_policy") or {}
    result = await run_with_retry(
        _attempt_send,
        max_attempts=int(retry_policy.get("max_attempts", 3)),
        base_delay_seconds=float(retry_policy.get("base_delay_seconds", 1)),
    )

    append_delivery_log(
        DINGTALK_LOG_FILE,
        {
            "platform": "dingtalk",
            "user_id": user_id or get_request_user_id(),
            "event_type": event_type,
            "success": result.get("success", False),
            "message": result.get("errmsg") or result.get("error", ""),
            "attempts": result.get("attempts"),
            "title": template["title"],
            **(extra_log_fields or {}),
        },
    )
    return result


def get_dingtalk_delivery_logs(limit: int = 50, user_id: str | None = None) -> list[dict[str, Any]]:
    items = list_delivery_logs(DINGTALK_LOG_FILE)
    if user_id:
        items = [item for item in items if item.get("user_id") == user_id]
    return items[:limit]


async def notify_dingtalk_warning_summary(warnings: list[dict[str, Any]], explicit_user_id: str | None = None) -> dict[str, Any]:
    config = _get_enabled_dingtalk_robot_config(explicit_user_id)
    if not config:
        return {"sent": False, "reason": "not_configured"}
    if not _event_enabled(config, "warning_summary"):
        return {"sent": False, "reason": "event_disabled"}
    if not warnings:
        return {"sent": False, "reason": "no_warnings"}

    first = warnings[0]
    result = await deliver_dingtalk_event(
        "warning_summary",
        {
            "student": first.get("student", "学生"),
            "level": first.get("level", "medium"),
            "trigger": first.get("trigger", "学习风险"),
            "description": first.get("description", ""),
        },
        config=config,
        user_id=config.get("user_id"),
    )
    return {"sent": result.get("success", False), "result": result}


def _build_review_url(review_id: str | None = None, student_id: str | None = None) -> str:
    """Build a clickable deep-link URL into the homework grading review page.

    Falls back gracefully when APP_BASE_URL is not configured: returns an
    empty string so the ActionCard still renders (just without a working link).
    """
    base = (settings.APP_BASE_URL or "").rstrip("/")
    if not base:
        # Derive a best-effort URL from scheme + domain when APP_BASE_URL is empty
        domain = settings.PUBLIC_WEB_DOMAIN or ""
        if domain:
            base = f"{settings.PUBLIC_WEB_SCHEME}://{domain}"
    if not base:
        return ""

    path = "/homework"
    params: list[str] = []
    if review_id:
        params.append(f"review_id={review_id}")
    if student_id:
        params.append(f"student_id={student_id}")
    query = ("?" + "&".join(params)) if params else ""
    return f"{base}{path}{query}"


async def notify_dingtalk_homework_review_completed(review_payload: dict[str, Any], explicit_user_id: str | None = None) -> dict[str, Any]:
    config = _get_enabled_dingtalk_robot_config(explicit_user_id)
    if not config:
        return {"sent": False, "reason": "not_configured"}
    if not _event_enabled(config, "homework_review_completed"):
        return {"sent": False, "reason": "event_disabled"}

    student_id = review_payload.get("student_id", "未知")
    review_id  = review_payload.get("review_id") or review_payload.get("homework_id")
    review_url = _build_review_url(review_id=review_id, student_id=student_id)

    # 构建错题摘要（只取前 5 条错题，不输出调试信息）
    issues: list = review_payload.get("issues") or []
    wrong_issues = [i for i in issues if not i.get("is_correct", True)]
    if wrong_issues:
        lines = []
        for idx, iss in enumerate(wrong_issues[:5], 1):
            kp   = iss.get("knowledge_point") or iss.get("topic") or ""
            desc = iss.get("description") or iss.get("reason") or ""
            line = f"> 错题 {idx}：{kp}" + (f"（{desc[:30]}）" if desc else "")
            lines.append(line)
        wrong_summary = "\n".join(lines) + "\n\n"
    else:
        wrong_summary = ""

    context = {
        "student_id":        student_id,
        "original_filename": review_payload.get("original_filename",
                             review_payload.get("graded_filename", "未知文件")),
        "score":             review_payload.get("score", "--"),
        "total_score":       review_payload.get("total_score", "--"),
        "wrong_summary":     wrong_summary,
        "review_url":        review_url,
    }

    if review_url:
        delivery_options = {
            "message_type": "action_card",
            "action_card": {
                "single_title": "登录平台查看并下载报告",
                "single_url":   review_url,
                "btn_orientation": "0",
                "hide_avatar":     "0",
            },
        }
    else:
        delivery_options = {"message_type": "markdown"}

    result = await deliver_dingtalk_event(
        "homework_review_completed",
        context,
        config=config,
        user_id=config.get("user_id"),
        delivery_options=delivery_options,
        extra_log_fields={
            "review_url": review_url,
            "review_id":  review_id or "",
        },
    )
    return {"sent": result.get("success", False), "result": result}


# ── 作业收集卡片 + 批量反馈卡片 ──────────────────────────────────────────────


def _build_base_url() -> str:
    base = (settings.APP_BASE_URL or "").rstrip("/")
    if not base:
        domain = settings.PUBLIC_WEB_DOMAIN or ""
        if domain:
            base = f"{settings.PUBLIC_WEB_SCHEME}://{domain}"
    return base


def _build_homework_upload_url(course: str | None = None) -> str:
    base = _build_base_url()
    if not base:
        return ""
    path = "/homework"
    if course:
        return f"{base}{path}?tab=upload&course={course}"
    return f"{base}{path}?tab=upload"


def _build_class_report_url(class_id: str | None = None) -> str:
    base = _build_base_url()
    if not base:
        return ""
    if class_id:
        return f"{base}/homework?class_id={class_id}"
    return f"{base}/homework"


async def notify_homework_collection_card(
    payload: dict[str, Any],
    *,
    user_id: str | None = None,
) -> dict[str, Any]:
    """Send an ActionCard to the DingTalk group inviting students to submit homework.

    Students tap the button -> browser opens platform homework upload page.
    """
    config = resolve_dingtalk_runtime_config(user_id)
    if not config or not config.get("enabled") or not config.get("webhook_url"):
        return {"sent": False, "reason": "not_configured"}

    course = payload.get("course_name", "")
    upload_url = _build_homework_upload_url(course)

    context = {
        "course_name": course or "课程作业",
        "teacher_name": payload.get("teacher_name", "老师"),
        "homework_title": payload.get("homework_title", "新作业"),
        "description": payload.get("description", "请按时提交作业"),
        "deadline": payload.get("deadline", "请查看平台"),
    }

    delivery_options: dict[str, Any]
    if upload_url:
        delivery_options = {
            "message_type": "action_card",
            "action_card": {
                "btn_orientation": "1",
                "buttons": [
                    {"title": "进入平台提交作业", "url": upload_url},
                ],
            },
        }
    else:
        delivery_options = {"message_type": "markdown"}

    result = await deliver_dingtalk_event(
        "homework_collection",
        context,
        config=config,
        user_id=user_id,
        delivery_options=delivery_options,
        extra_log_fields={"course": course, "upload_url": upload_url},
    )
    return {"sent": result.get("success", False), "result": result, "upload_url": upload_url}


async def notify_batch_review_summary(
    payload: dict[str, Any],
    *,
    user_id: str | None = None,
) -> dict[str, Any]:
    """Send a batch grading summary ActionCard to the DingTalk group.

    Shows avg/max/min scores, common issues, and buttons to view reports.
    """
    config = resolve_dingtalk_runtime_config(user_id)
    if not config or not config.get("enabled") or not config.get("webhook_url"):
        return {"sent": False, "reason": "not_configured"}

    course = payload.get("course_name", "")
    class_id = payload.get("class_id")
    report_url = _build_class_report_url(class_id)

    issues_list = payload.get("common_issues") or []
    if issues_list:
        lines = [f"> {i+1}. {iss}" for i, iss in enumerate(issues_list[:5])]
        top_issues = "**常见错误：**\n" + "\n".join(lines)
    else:
        top_issues = ""

    context = {
        "course_name": course or "课程",
        "reviewed_count": str(payload.get("reviewed_count", 0)),
        "total_count": str(payload.get("total_count", 0)),
        "avg_score": str(payload.get("avg_score", "--")),
        "max_score": str(payload.get("max_score", "--")),
        "min_score": str(payload.get("min_score", "--")),
        "top_issues": top_issues,
    }

    delivery_options: dict[str, Any]
    if report_url:
        delivery_options = {
            "message_type": "action_card",
            "action_card": {
                "btn_orientation": "1",
                "buttons": [
                    {"title": "查看班级学情报告", "url": report_url},
                    {"title": "查看个人批改详情", "url": _build_base_url() + "/homework"},
                ],
            },
        }
    else:
        delivery_options = {"message_type": "markdown"}

    result = await deliver_dingtalk_event(
        "batch_review_summary",
        context,
        config=config,
        user_id=user_id,
        delivery_options=delivery_options,
        extra_log_fields={"course": course, "report_url": report_url},
    )
    return {"sent": result.get("success", False), "result": result, "report_url": report_url}
