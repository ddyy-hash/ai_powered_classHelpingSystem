from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

import services.intelligence.warning.main as warning_main
from services.intelligence.warning.main import router


class _FakeCountResult:
    def __init__(self, count):
        self._count = count

    def scalar(self):
        return self._count


class _FakeRowsResult:
    def __init__(self, warnings):
        self._warnings = warnings

    def scalars(self):
        return self

    def all(self):
        return self._warnings


class _FakeSession:
    def __init__(self, warnings):
        self._warnings = warnings
        self._call_count = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def execute(self, _query):
        self._call_count += 1
        if self._call_count == 1:
            return _FakeCountResult(len(self._warnings))
        return _FakeRowsResult(self._warnings)


async def _fake_get_review_results_for_student(_student_id):
    return [{"review_id": "demo-review"}]


def _fake_build_portrait_snapshot(student_id, _reviews):
    return {"student_id": student_id, "weak_points": []}


def _fake_build_warning_from_diagnosis(student_id, student_name, _snapshot):
    return {
        "student": student_name,
        "evidence": [{"label": "IO流"}],
        "suggestions": ["补做一次专项练习"],
        "risk_factors": [{"knowledge_point": "IO流", "mastery_gap": 0.24}],
        "recommended_actions": ["复习 try-with-resources"],
    }


def test_warning_list_route_exposes_course_name_for_frontend_filters(monkeypatch):
    warnings = [
        SimpleNamespace(
            warning_id="warn-1",
            student_id="student-1",
            student_name="张三",
            course_name="面向对象程序设计（Java）",
            warning_type=SimpleNamespace(value="attention_drop"),
            level=SimpleNamespace(value="medium"),
            description="近期 IO 流题目存在波动。",
            created_at=None,
            status="active",
            trigger_reason="IO流",
            suggestions='["补做一次专项练习"]',
        )
    ]

    monkeypatch.setattr(warning_main, "AsyncSessionLocal", lambda: _FakeSession(warnings))
    monkeypatch.setattr(warning_main, "get_review_results_for_student", _fake_get_review_results_for_student)
    monkeypatch.setattr(warning_main, "build_portrait_snapshot", _fake_build_portrait_snapshot)
    monkeypatch.setattr(warning_main, "build_warning_from_diagnosis", _fake_build_warning_from_diagnosis)

    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)

    response = client.get("/warning")

    assert response.status_code == 200
    payload = response.json()["data"]["items"][0]
    assert payload["course"] == "面向对象程序设计（Java）"
    assert payload["course_name"] == "面向对象程序设计（Java）"
