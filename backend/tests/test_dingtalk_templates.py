from services.adapt.gateway.templates import (
    DEFAULT_DINGTALK_TEMPLATES,
    render_dingtalk_template,
)


def test_render_dingtalk_template_uses_defaults():
    rendered = render_dingtalk_template(
        "warning_summary",
        {},
        {
            "student": "Student A",
            "level": "high",
            "trigger": "loop control",
            "description": "The same issue appeared repeatedly.",
        },
    )

    assert "Student A" in rendered["text"]
    assert "loop control" in rendered["text"]
    assert rendered["title"]


def test_render_dingtalk_template_prefers_custom_template():
    rendered = render_dingtalk_template(
        "sync_summary",
        {
            "sync_summary": {
                "title": "Custom sync title",
                "text": "Homework total: {{ homework_total }}",
            }
        },
        {"homework_total": 12},
    )

    assert rendered["title"] == "Custom sync title"
    assert rendered["text"] == "Homework total: 12"


def test_render_dingtalk_template_supports_compact_placeholders():
    rendered = render_dingtalk_template(
        "warning_summary",
        {
            "warning_summary": {
                "title": "Alert",
                "text": "{{student}} - {{level}} - {{trigger}}",
            }
        },
        {
            "student": "Alice",
            "level": "high",
            "trigger": "late homework",
        },
    )

    assert rendered["text"] == "Alice - high - late homework"


def test_default_templates_cover_all_supported_events():
    assert {"test_message", "sync_summary", "warning_summary", "homework_review_completed"} <= set(
        DEFAULT_DINGTALK_TEMPLATES
    )
