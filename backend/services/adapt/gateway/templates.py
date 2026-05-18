from __future__ import annotations

import re


DEFAULT_DINGTALK_TEMPLATES = {
    "test_message": {
        "title": "教学闭环能力确认",
        "text": (
            "平台已完成钉钉联调。\n"
            "1. 作业支持自动检测、自动批改与评分回传。\n"
            "2. 批改结果会同步到平台老师可查看的学生学情界面。\n"
            "3. 老师可先在平台复核，再决定是否将学情报告推送到钉钉群。\n"
            "4. 当前确认消息由 {{ app_name }} 发送，用于校验通知链路可用。"
        ),
    },
    "sync_summary": {
        "title": "教学数据同步摘要",
        "text": (
            "本次已完成教学数据同步。\n"
            "作业总数：{{ homework_total }}\n"
            "活动预警：{{ warning_total }}\n"
            "知识片段：{{ rag_total }}\n"
            "同步时间：{{ synced_at }}\n"
            "如需对学生学情进行群内通报，请先由老师在平台完成复核。"
        ),
    },
    "warning_summary": {
        "title": "学生学习预警摘要",
        "text": (
            "学生：{{ student }}\n"
            "风险等级：{{ level }}\n"
            "触发项：{{ trigger }}\n"
            "说明：{{ description }}\n"
            "建议老师先在平台学情界面查看详情，再决定是否推送至钉钉群。"
        ),
    },
    "homework_review_completed": {
        "title": "作业批改完成",
        "text": (
            "**{{ original_filename }}**\n\n"
            "学生：{{ student_id }}\n"
            "得分：**{{ score }} / {{ total_score }}**\n\n"
            "{{ wrong_summary }}"
            "点击下方按钮登录平台查看完整批改报告并下载。"
        ),
    },
    "teacher_review_report": {
        "title": "老师复核后学情报告",
        "text": (
            "学生：{{ student_name }}\n"
            "得分：{{ score_text }}\n"
            "风险等级：{{ risk }}\n"
            "批改摘要：{{ summary }}\n"
            "薄弱点：{{ weak_points }}\n"
            "老师建议：{{ teacher_actions }}\n"
            "推荐练习数：{{ recommended_exercise_count }}\n"
            "说明：{{ push_guidance }}"
        ),
    },
    "homework_collection": {
        "title": "{{ course_name }} - 作业提交通知",
        "text": (
            "**{{ course_name }}**\n\n"
            "{{ teacher_name }} 老师发布了新作业：\n\n"
            "**{{ homework_title }}**\n\n"
            "{{ description }}\n\n"
            "截止时间：{{ deadline }}\n\n"
            "---\n"
            "点击下方按钮进入平台提交作业，"
            "AI 将自动批改并反馈到本群。"
        ),
    },
    "batch_review_summary": {
        "title": "{{ course_name }} - 批改汇总",
        "text": (
            "**{{ course_name }} 作业批改汇总**\n\n"
            "已批改：{{ reviewed_count }} 份 / 共 {{ total_count }} 份\n"
            "班级平均分：**{{ avg_score }}**\n"
            "最高分：{{ max_score }}　最低分：{{ min_score }}\n\n"
            "{{ top_issues }}\n\n"
            "---\n"
            "点击下方按钮查看完整班级学情报告。"
        ),
    },
}

PLACEHOLDER_PATTERN = re.compile(r"{{\s*([a-zA-Z0-9_]+)\s*}}")


def render_dingtalk_template(template_name: str, custom_templates: dict, context: dict) -> dict:
    template = (custom_templates or {}).get(template_name) or DEFAULT_DINGTALK_TEMPLATES[template_name]
    replacements = context or {}
    rendered = {}

    for key, value in template.items():
        text = str(value)
        rendered[key] = PLACEHOLDER_PATTERN.sub(
            lambda match: str(replacements.get(match.group(1), "")),
            text,
        )

    return rendered
