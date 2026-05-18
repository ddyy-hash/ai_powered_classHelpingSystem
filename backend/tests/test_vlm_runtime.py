from services.knowledge.vlm import main as vlm_main


def test_preload_vlm_runtime_records_success(monkeypatch):
    monkeypatch.setattr(vlm_main, "_probe_vlm_sidecar", lambda endpoint, timeout: {"available": True, "engine": "sidecar"})

    status = vlm_main.preload_vlm_runtime()

    assert status["initialized"] is True
    assert status["engine"] == "sidecar"
    assert status["last_error"] is None
    assert status["last_preload_at"]


def test_preload_vlm_runtime_records_last_error_on_failure(monkeypatch):
    monkeypatch.setattr(vlm_main, "_probe_vlm_sidecar", lambda endpoint, timeout: {"available": False, "error": "connection_failed"})

    status = vlm_main.preload_vlm_runtime()

    assert status["initialized"] is False
    assert status["fallback_reason"] == "sidecar_unavailable"
    assert status["last_error"] == "connection_failed"


def test_get_vlm_registry_status_refreshes_live_sidecar_state(monkeypatch):
    monkeypatch.setattr(
        vlm_main,
        "_probe_vlm_sidecar",
        lambda endpoint, timeout: {
            "available": True,
            "engine": "ollama_native",
            "device": "cuda",
            "model_name": "qwen2.5vl",
        },
    )

    vlm_main._vlm_state.update(
        {
            "recommended_model": "Qwen/Qwen2.5-VL-7B-Instruct-AWQ",
            "requested_device": "cuda",
            "actual_model": None,
            "actual_device": "offline",
            "initialized": False,
            "loaded_models": [],
            "fallback_reason": "sidecar_unavailable",
            "last_preload_at": None,
            "last_error": None,
            "engine": "sidecar",
            "sidecar_endpoint": "http://127.0.0.1:8010",
        }
    )

    status = vlm_main.get_vlm_registry_status()

    assert status["initialized"] is True
    assert status["actual_model"] == "qwen2.5vl"
    assert status["engine"] == "ollama_native"
