from pathlib import Path


SCRIPT_PATH = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "linux"
    / "start_native_stack_admin.sh"
)
WRAPPER_PATH = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "linux"
    / "start_all.sh"
)


def _read_env_value_body() -> str:
    source = SCRIPT_PATH.read_text(encoding="utf-8")
    marker = "read_env_value() {"
    after_marker = source.split(marker, 1)[1]
    return after_marker.split("\n}\n", 1)[0]


def test_read_env_value_tolerates_missing_optional_keys():
    body = _read_env_value_body()

    assert "grep -E" in body
    assert "|| true" in body
    assert "tr -d '\\r'" in body


def test_sync_local_native_env_still_considers_research_vlm_endpoint():
    source = SCRIPT_PATH.read_text(encoding="utf-8")

    assert "RESEARCH_VLM_ENDPOINT" in source


def test_start_all_wrapper_delegates_to_admin_script():
    source = WRAPPER_PATH.read_text(encoding="utf-8")

    assert 'exec "$SCRIPT_DIR/start_native_stack_admin.sh" "$@"' in source


def test_build_frontend_reuses_existing_dist_when_build_fails():
    source = SCRIPT_PATH.read_text(encoding="utf-8")

    assert '[[ -f "$FRONTEND_DIR/dist/index.html" ]]' in source
    assert 'Frontend build failed; reusing existing dist' in source
