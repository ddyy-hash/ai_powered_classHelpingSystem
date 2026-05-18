from services.adapt.gateway.dingtalk import build_dingtalk_robot_message


def test_build_dingtalk_robot_message_supports_action_card_buttons():
    payload = build_dingtalk_robot_message(
        title="老师复核后学情报告",
        text="学生：张三\n得分：82/100",
        message_type="action_card",
        action_card={
            "single_title": "查看学生学情",
            "single_url": "https://example.com/portrait/student-1",
            "btn_orientation": "0",
            "hide_avatar": "0",
        },
    )

    assert payload["msgtype"] == "actionCard"
    assert payload["actionCard"]["title"] == "老师复核后学情报告"
    assert payload["actionCard"]["singleTitle"] == "查看学生学情"
    assert payload["actionCard"]["singleURL"] == "https://example.com/portrait/student-1"


def test_build_dingtalk_robot_message_supports_action_card_multi_buttons():
    payload = build_dingtalk_robot_message(
        title="老师复核后学情报告",
        text="学生：张三\n得分：82/100",
        message_type="action_card",
        action_card={
            "buttons": [
                {"title": "查看学生学情", "url": "https://example.com/app/portrait/student-1"},
                {"title": "下载批改文件", "url": "https://example.com/api/v1/homework_review/review-1/download"},
            ],
            "btn_orientation": "1",
            "hide_avatar": "0",
        },
    )

    assert payload["msgtype"] == "actionCard"
    assert payload["actionCard"]["btnOrientation"] == "1"
    assert payload["actionCard"]["btns"][0]["title"] == "查看学生学情"
    assert payload["actionCard"]["btns"][1]["actionURL"].endswith("/download")
