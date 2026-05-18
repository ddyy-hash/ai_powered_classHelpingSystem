from services.adapt.gateway.dingtalk import (
    build_dingtalk_robot_message,
    build_dingtalk_robot_signed_url,
)
from services.adapt.gateway.state import configure_platform_state, get_platform_snapshot


def test_build_dingtalk_robot_signed_url_adds_signature():
    url = build_dingtalk_robot_signed_url(
        "https://oapi.dingtalk.com/robot/send?access_token=test-token",
        "SECtest-secret",
        timestamp_ms=1712900000000,
    )

    assert "timestamp=1712900000000" in url
    assert "&sign=" in url


def test_build_dingtalk_robot_message_includes_keyword_and_summary():
    payload = build_dingtalk_robot_message(
        title="平台同步测试",
        text="同步任务已触发",
        keyword="课堂助手",
    )

    assert payload["msgtype"] == "markdown"
    assert "课堂助手" in payload["markdown"]["title"]
    assert "同步任务已触发" in payload["markdown"]["text"]


def test_configure_platform_state_marks_dingtalk_robot_connected():
    configure_platform_state(
        "dingtalk",
        {
            "enabled": True,
            "mode": "robot",
            "webhook_url": "https://oapi.dingtalk.com/robot/send?access_token=test-token",
            "sign_secret": "SECxxx",
        },
    )

    snapshot = get_platform_snapshot("dingtalk")

    assert snapshot["platform"] == "dingtalk"
    assert snapshot["connected"] is True
    assert snapshot["mode"] == "robot"
