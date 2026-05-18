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


def test_warning_trends_route_includes_knowledge_point_signals(monkeypatch):
    warnings = [
        SimpleNamespace(
            student_id="stu-1",
            student_name="张三",
            level=SimpleNamespace(value="high"),
            trigger_reason="循环控制",
            status="active",
        ),
        SimpleNamespace(
            student_id="stu-2",
            student_name="李四",
            level=SimpleNamespace(value="medium"),
            trigger_reason="条件判断",
            status="active",
        ),
    ]

    async def fake_get_review_results_for_student(_student_id):
        return [{"source": "review"}]

    def fake_build_portrait_snapshot(student_id, _reviews):
        return {"student_id": student_id}

    def fake_build_warning_from_diagnosis(student_id, student_name, _snapshot):
        if student_id == "stu-1":
            return {
                "student": student_name,
                "risk_factors": [{"knowledge_point": "循环控制"}],
                "evidence": [{"label": "循环控制"}],
            }
        return {
            "student": student_name,
            "risk_factors": [{"knowledge_point": "条件判断"}],
            "evidence": [{"label": "条件判断"}],
        }

    monkeypatch.setattr(
        warning_main,
        "AsyncSessionLocal",
        lambda: _FakeSession(warnings),
    )
    monkeypatch.setattr(
        warning_main,
        "get_review_results_for_student",
        fake_get_review_results_for_student,
    )
    monkeypatch.setattr(
        warning_main,
        "build_portrait_snapshot",
        fake_build_portrait_snapshot,
    )
    monkeypatch.setattr(
        warning_main,
        "build_warning_from_diagnosis",
        fake_build_warning_from_diagnosis,
    )

    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)

    response = client.get("/warning/trends")

    assert response.status_code == 200
    payload = response.json()["data"]
    assert payload["high"] == 1
    assert payload["top_trigger"] == "循环控制"
    assert payload["top_knowledge_points"][0]["knowledge_point"] == "循环控制"
