from fastapi import FastAPI
from fastapi.testclient import TestClient

from services.data.portrait.main import router


def test_portrait_weaknesses_returns_empty_when_no_real_data(monkeypatch):
    app = FastAPI()
    app.include_router(router)

    async def fake_get_review_results_for_student(student_id: str):
        return []

    monkeypatch.setattr(
        "services.data.portrait.main.get_review_results_for_student",
        fake_get_review_results_for_student,
    )
    monkeypatch.setattr(
        "services.data.portrait.main.build_portrait_snapshot",
        lambda student_id, reviews: {
            "weak_points": [],
            "next_actions": [],
        },
    )

    client = TestClient(app)
    response = client.get("/portrait/student-1/weaknesses")

    assert response.status_code == 200
    payload = response.json()["data"]
    assert payload["weaknesses"] == []
    assert payload["next_actions"] == []
