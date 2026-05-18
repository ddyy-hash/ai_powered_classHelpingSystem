from fastapi.testclient import TestClient

from services.knowledge.vlm.sidecar_app import create_vlm_sidecar_app


def test_vlm_sidecar_health_reports_configured_runtime():
    app = create_vlm_sidecar_app(
        {
            "VLM_SIDECAR_MODEL": "Qwen/Qwen2.5-VL-7B-Instruct-AWQ",
            "VLM_SIDECAR_DEVICE": "cuda",
            "VLM_SIDECAR_ENGINE": "stub",
        }
    )
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()["data"]
    assert payload["engine"] == "stub"
    assert payload["model_name"] == "Qwen/Qwen2.5-VL-7B-Instruct-AWQ"
    assert payload["device"] == "cuda"


def test_vlm_sidecar_grade_homework_returns_marks_and_issues():
    app = create_vlm_sidecar_app(
        {
            "VLM_SIDECAR_MODEL": "Qwen/Qwen2.5-VL-7B-Instruct-AWQ",
            "VLM_SIDECAR_DEVICE": "cuda",
            "VLM_SIDECAR_ENGINE": "stub",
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
    assert isinstance(payload["marks"], list)
    assert isinstance(payload["issues"], list)
    assert "score" in payload
    assert "total_score" in payload

