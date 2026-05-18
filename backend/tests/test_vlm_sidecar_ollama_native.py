from fastapi.testclient import TestClient

from services.knowledge.vlm import sidecar_app
from services.knowledge.vlm.sidecar_app import create_vlm_sidecar_app


def test_ollama_native_health_reports_ready_model(monkeypatch):
    async def fake_probe(base_url: str, model_name: str) -> dict:
        assert base_url == "http://127.0.0.1:11434"
        assert model_name == "qwen2.5vl"
        return {"available": True, "model_present": True}

    monkeypatch.setattr(sidecar_app, "_probe_ollama_native_backend", fake_probe)

    app = create_vlm_sidecar_app(
        {
            "VLM_SIDECAR_ENGINE": "ollama_native",
            "OLLAMA_BASE_URL": "http://127.0.0.1:11434",
            "OLLAMA_MODEL": "qwen2.5vl",
            "VLM_SIDECAR_DEVICE": "cuda",
        }
    )
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()["data"]
    assert payload["engine"] == "ollama_native"
    assert payload["upstream_ready"] is True
    assert payload["model_name"] == "qwen2.5vl"


def test_ollama_native_health_returns_503_when_model_is_missing(monkeypatch):
    async def fake_probe(base_url: str, model_name: str) -> dict:
        return {"available": True, "model_present": False}

    monkeypatch.setattr(sidecar_app, "_probe_ollama_native_backend", fake_probe)

    app = create_vlm_sidecar_app(
        {
            "VLM_SIDECAR_ENGINE": "ollama_native",
            "OLLAMA_BASE_URL": "http://127.0.0.1:11434",
            "OLLAMA_MODEL": "qwen2.5vl",
        }
    )
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 503
    payload = response.json()["data"]
    assert payload["upstream_ready"] is False
    assert payload["engine"] == "ollama_native"


def test_ollama_native_grade_homework_parses_structured_payload(monkeypatch):
    async def fake_grade(**kwargs):
        return {
            "score": 91,
            "total_score": 100,
            "summary": "Ollama native grading completed.",
            "marks": [{"question_number": 1, "correct": True, "bbox": [0.1, 0.1, 0.2, 0.2]}],
            "issues": [],
        }

    monkeypatch.setattr(sidecar_app, "_call_ollama_native_backend", fake_grade)

    app = create_vlm_sidecar_app(
        {
            "VLM_SIDECAR_ENGINE": "ollama_native",
            "OLLAMA_BASE_URL": "http://127.0.0.1:11434",
            "OLLAMA_MODEL": "qwen2.5vl",
        }
    )
    client = TestClient(app)

    response = client.post(
        "/grade/homework",
        json={
            "mime_type": "image/png",
            "prompt": "请定位题目并返回批改证据",
            "image_base64": "ZmFrZQ==",
        },
    )

    assert response.status_code == 200
    payload = response.json()["data"]
    assert payload["summary"] == "Ollama native grading completed."
    assert payload["score"] == 91
    assert payload["marks"][0]["question_number"] == 1


def test_ollama_native_grade_homework_returns_502_on_upstream_failure(monkeypatch):
    async def fake_grade(**kwargs):
        raise RuntimeError("ollama backend unavailable")

    monkeypatch.setattr(sidecar_app, "_call_ollama_native_backend", fake_grade)

    app = create_vlm_sidecar_app(
        {
            "VLM_SIDECAR_ENGINE": "ollama_native",
            "OLLAMA_BASE_URL": "http://127.0.0.1:11434",
            "OLLAMA_MODEL": "qwen2.5vl",
        }
    )
    client = TestClient(app, raise_server_exceptions=False)

    response = client.post(
        "/grade/homework",
        json={
            "mime_type": "image/png",
            "prompt": "请定位题目并返回批改证据",
            "image_base64": "ZmFrZQ==",
        },
    )

    assert response.status_code == 502
    payload = response.json()["detail"]
    assert payload["engine"] == "ollama_native"
    assert "ollama backend unavailable" in payload["error"]
