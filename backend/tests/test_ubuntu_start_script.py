from pathlib import Path


def test_ubuntu_start_script_exists_and_contains_expected_startup_steps():
    repo_root = Path(__file__).resolve().parents[2]
    script_path = repo_root / "scripts" / "linux" / "start_native_stack_admin.sh"

    assert script_path.exists(), "Ubuntu start script is missing"

    script_text = script_path.read_text(encoding="utf-8")
    assert script_text.startswith("#!/usr/bin/env bash\n")
    assert "ensure_service_started postgresql" in script_text
    assert "ensure_service_started redis-server" in script_text
    assert "start_minio" in script_text
    assert "start_elasticsearch" in script_text
    assert "start_neo4j" in script_text
    assert "start_vlm_sidecar" in script_text
    assert "start_backend" in script_text
    assert "build_frontend" in script_text
    assert "configure_nginx" in script_text
    assert "start_cloudflared" in script_text
