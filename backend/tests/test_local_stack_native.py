from __future__ import annotations

import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import scripts.local_stack as local_stack


def test_build_prepare_report_includes_windows_native_install_guidance():
    env = local_stack.build_local_native_env({"LOCAL_NATIVE_RUNTIME_ROOT": "runtime/native"})
    runtime_root = ROOT_DIR / ".tmp" / "test-local-stack-native" / "runtime" / "native"
    runtime_root.mkdir(parents=True, exist_ok=True)
    status = {
        "postgres": {"port": 5432, "open": True},
        "neo4j": {"port": 17687, "open": False},
        "redis": {"port": 6379, "open": False, "command": None},
        "minio": {"port": 9000, "open": False, "command": None},
        "elasticsearch": {"port": 9200, "open": False, "command": None},
        "ollama": {"port": 11434, "open": False, "command": None},
        "vlm_sidecar": {"port": 8010, "open": False},
        "backend": {"port": 8000, "open": False},
        "frontend": {"port": 3000, "open": False},
    }

    report = local_stack.build_prepare_report(env, runtime_root, status)

    assert report["env_file"].endswith("backend\\.env.local-native")
    assert report["runtime_root"] == str(runtime_root)

    redis = report["services"]["redis"]
    assert redis["status"] == "missing"
    assert redis["install_script"].endswith("scripts\\windows\\install_memurai.ps1")
    assert "Memurai" in redis["fix_action"]

    ollama = report["services"]["ollama"]
    assert ollama["download_url"].startswith("https://ollama.com")
    assert "qwen2.5vl" in ollama["next_step"]
    assert "11434" in ollama["fix_action"]

    neo4j = report["services"]["neo4j"]
    assert neo4j["status"] == "not_running"
    assert "17687" in neo4j["fix_action"]


def test_build_check_targets_preserves_required_validation_order():
    targets = local_stack.build_check_targets()

    assert [target["name"] for target in targets] == [
        "ports_and_processes",
        "backend_registry",
        "backend_runtime",
        "vlm_sidecar_health",
        "frontend_home",
        "sse_stream",
    ]
    assert targets[-1]["url"].endswith("/api/v1/chat/message/stream")


def test_build_prepare_report_marks_neo4j_invalid_when_port_is_not_bolt():
    env = local_stack.build_local_native_env({"LOCAL_NATIVE_RUNTIME_ROOT": "runtime/native"})
    runtime_root = tmp_path = Path.cwd() / "runtime" / "native"
    status = {
        "postgres": {"port": 5432, "open": True},
        "neo4j": {"port": 17687, "open": True, "bolt_ready": False, "error": "handshake failed"},
        "redis": {"port": 6379, "open": True, "command": "memurai.exe"},
        "minio": {"port": 9000, "open": True, "command": "minio.exe", "console_open": True},
        "elasticsearch": {"port": 9200, "open": True, "command": "elasticsearch.bat"},
        "ollama": {"port": 11434, "open": True, "command": "ollama.exe"},
        "vlm_sidecar": {"port": 8010, "open": True},
        "backend": {"port": 8000, "open": True},
        "frontend": {"port": 3000, "open": True, "command": "npm.cmd"},
    }

    report = local_stack.build_prepare_report(env, runtime_root, status)

    neo4j = report["services"]["neo4j"]
    assert neo4j["status"] == "invalid_endpoint"
    assert "handshake failed" in neo4j["fix_action"]
