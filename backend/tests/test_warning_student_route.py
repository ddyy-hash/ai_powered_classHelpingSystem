from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

import services.intelligence.warning.main as warning_main
from services.intelligence.warning.main import router


class _FakeResult:
    def __init__(self, warnings):
        self._warnings = warnings

    def scalars(self):
        return self

    def all(self):
        return self._warnings


class _FakeSession:
    def __init__(self, warnings):
        self._warnings = warnings

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def execute(self, _query):
        return _FakeResult(self._warnings)


async def _fake_get_review_results_for_student(_student_id):
    return [{"review_id": "demo-review"}]


def _fake_build_portrait_snapshot(student_id, _reviews):
    return {"student_id": student_id, "weak_points": []}


def _fake_build_warning_from_diagnosis(student_id, student_name, _snapshot):
    return {
        "student": student_name,
        "evidence": [{"label": "IO流"}],
        "suggestions": ["补做 1 次 IO 流专项练习"],
        "risk_factors": [{"knowledge_point": "IO流", "mastery_gap": 0.24}],
        "recommended_actions": ["复习 try-with-resources"],
    }


def test_warning_student_route_accepts_plain_string_status(monkeypatch):
    warnings = [
        SimpleNamespace(
            warning_id="warn-1",
            student_id="student-1",
            student_name="张三",
            warning_type=SimpleNamespace(value="attention_drop"),
            level=SimpleNamespace(value="medium"),
            risk_score=0.58,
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

    response = client.get("/warning/student/student-1")

    assert response.status_code == 200
    payload = response.json()["data"]
    assert payload["student_id"] == "student-1"
    assert payload["warnings"][0]["status"] == "active"
