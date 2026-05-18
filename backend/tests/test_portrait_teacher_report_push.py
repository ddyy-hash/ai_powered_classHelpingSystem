from fastapi import FastAPI
from fastapi.testclient import TestClient

from common.models.response import UserResponse
from services.base.auth.main import get_current_user
from services.data.portrait.main import router


def test_push_teacher_report_uses_current_teacher_binding(monkeypatch):
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: UserResponse(
        id="teacher-1",
        username="teacher",
        email="teacher@example.com",
        role="teacher",
        status="active",
        roles=["teacher"],
        permissions=[],
    )

    async def fake_build_teacher_report_payload_for_student(student_id, teacher_user_id=None):
        return {
            "student_id": student_id,
            "review_id": "review-1",
            "title": "张三学情反馈",
            "student_name": "张三",
            "score_text": "82/100",
            "risk": "高风险",
            "summary": "函数调用和条件分支有明显失分。",
            "weak_points": ["函数应用", "条件判断"],
            "teacher_actions": ["讲评函数调用", "补充条件分支专项训练"],
            "recommended_exercise_count": 2,
            "push_guidance": "老师可在平台复核后决定是否推送到钉钉群。",
        }

    monkeypatch.setattr(
        "services.data.portrait.main._build_teacher_report_payload_for_student",
        fake_build_teacher_report_payload_for_student,
    )
    monkeypatch.setattr(
        "services.data.portrait.main.resolve_dingtalk_runtime_config",
        lambda user_id: {
            "mode": "robot",
            "enabled": True,
            "webhook_url": "https://oapi.dingtalk.com/robot/send?access_token=test-token",
            "sign_secret": "SECdemo",
            "keyword": "",
            "message_templates": {},
            "retry_policy": {"max_attempts": 1, "base_delay_seconds": 0},
        },
    )
    monkeypatch.setattr("services.data.portrait.main.settings.APP_BASE_URL", "https://edu.example.com")
    monkeypatch.setattr("services.data.portrait.main.settings.API_PUBLIC_BASE_URL", "https://edu.example.com/api/v1")

    captured = {}

    async def fake_deliver_event(event_type, context, *, config, user_id=None, extra_log_fields=None, delivery_options=None):
        captured["event_type"] = event_type
        captured["context"] = context
        captured["user_id"] = user_id
        captured["extra_log_fields"] = extra_log_fields
        captured["delivery_options"] = delivery_options
        return {"success": True, "errmsg": "", "attempts": 1}

    monkeypatch.setattr("services.data.portrait.main.deliver_dingtalk_event", fake_deliver_event)

    client = TestClient(app)
    response = client.post("/portrait/student-1/teacher-report/push")

    assert response.status_code == 200
    assert response.json()["data"]["report"]["student_name"] == "张三"
    assert captured["event_type"] == "teacher_review_report"
    assert captured["user_id"] == "teacher-1"
    assert captured["extra_log_fields"]["student_id"] == "student-1"
    assert captured["context"]["teacher_actions"] == "讲评函数调用；补充条件分支专项训练"
    assert captured["delivery_options"]["message_type"] == "action_card"
    assert len(captured["delivery_options"]["action_card"]["buttons"]) == 2
    assert captured["delivery_options"]["action_card"]["buttons"][0]["url"] == "https://edu.example.com/app/portrait/student-1"
    assert captured["delivery_options"]["action_card"]["buttons"][1]["url"] == "https://edu.example.com/api/v1/homework_review/review-1/download"
