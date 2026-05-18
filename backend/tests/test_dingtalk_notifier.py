from __future__ import annotations

import asyncio
from pathlib import Path
from uuid import uuid4

from services.adapt.gateway.notifier import (
    notify_dingtalk_homework_review_completed,
    notify_dingtalk_warning_summary,
)
from services.adapt.gateway.state import configure_platform_state, platform_configs


def setup_function():
    platform_configs.clear()


def _isolate_gateway_state(monkeypatch) -> None:
    sandbox_dir = Path(__file__).resolve().parent / "_tmp_dingtalk_notifier" / uuid4().hex
    sandbox_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(
        "services.adapt.gateway.state.PLATFORM_STATE_FILE",
        sandbox_dir / "platforms.json",
    )
    monkeypatch.setattr(
        "services.adapt.gateway.user_bindings.DINGTALK_USER_BINDINGS_FILE",
        sandbox_dir / "dingtalk_user_bindings.json",
    )
    monkeypatch.setattr(
        "services.adapt.gateway.notifier.DINGTALK_LOG_FILE",
        sandbox_dir / "dingtalk_logs.json",
    )
    platform_configs.clear()


def test_notify_dingtalk_warning_summary_skips_when_not_configured(monkeypatch):
    _isolate_gateway_state(monkeypatch)

    result = asyncio.run(notify_dingtalk_warning_summary([]))

    assert result["sent"] is False
    assert result["reason"] == "not_configured"


def test_notify_dingtalk_warning_summary_sends_when_robot_enabled(monkeypatch):
    _isolate_gateway_state(monkeypatch)
    configure_platform_state(
        "dingtalk",
        {
            "platform": "dingtalk",
            "mode": "robot",
            "webhook_url": "https://oapi.dingtalk.com/robot/send?access_token=test-token",
            "sign_secret": "SECdemo",
            "keyword": "classroom",
            "notification_events": ["warning_summary"],
            "enabled": True,
        },
    )

    calls = {}

    async def fake_send_dingtalk_robot_message(**kwargs):
        calls.update(kwargs)
        return {"success": True, "errmsg": ""}

    monkeypatch.setattr(
        "services.adapt.gateway.notifier.send_dingtalk_robot_message",
        fake_send_dingtalk_robot_message,
    )

    result = asyncio.run(
        notify_dingtalk_warning_summary(
            [
                {
                    "student": "Student A",
                    "level": "high",
                    "trigger": "loop control",
                    "description": "The same issue appeared repeatedly.",
                }
            ]
        )
    )

    assert result["sent"] is True
    assert calls["keyword"] == "classroom"
    assert "Student A" in calls["text"]


def test_notify_dingtalk_warning_summary_respects_event_toggle(monkeypatch):
    _isolate_gateway_state(monkeypatch)
    configure_platform_state(
        "dingtalk",
        {
            "platform": "dingtalk",
            "mode": "robot",
            "webhook_url": "https://oapi.dingtalk.com/robot/send?access_token=test-token",
            "enabled": True,
            "notification_events": ["homework_review_completed"],
        },
    )

    result = asyncio.run(
        notify_dingtalk_warning_summary(
            [
                {
                    "student": "Student A",
                    "level": "high",
                    "trigger": "loop control",
                    "description": "The same issue appeared repeatedly.",
                }
            ]
        )
    )

    assert result["sent"] is False
    assert result["reason"] == "event_disabled"


def test_notify_dingtalk_homework_review_completed_sends_when_enabled(monkeypatch):
    _isolate_gateway_state(monkeypatch)
    configure_platform_state(
        "dingtalk",
        {
            "platform": "dingtalk",
            "mode": "robot",
            "webhook_url": "https://oapi.dingtalk.com/robot/send?access_token=test-token",
            "keyword": "classroom",
            "notification_events": ["homework_review_completed"],
            "enabled": True,
        },
    )

    calls = {}

    async def fake_send_dingtalk_robot_message(**kwargs):
        calls.update(kwargs)
        return {"success": True, "errmsg": ""}

    monkeypatch.setattr(
        "services.adapt.gateway.notifier.send_dingtalk_robot_message",
        fake_send_dingtalk_robot_message,
    )

    result = asyncio.run(
        notify_dingtalk_homework_review_completed(
            {
                "student_id": "demo-student",
                "original_filename": "sample_homework.png",
                "score": 92,
                "total_score": 100,
                "status": "completed",
                "summary": "Review finished",
            }
        )
    )

    assert result["sent"] is True
    assert "sample_homework.png" in calls["text"]
