import socket

import local_native
from local_native import build_local_native_env, LOCAL_NATIVE_PORTS


def test_local_native_env_pins_expected_windows_ports():
    env = build_local_native_env({})

    assert env["PORT"] == "8000"
    assert env["NEO4J_PORT"] == "17687"
    assert env["RESEARCH_VLM_ENDPOINT"] == "http://127.0.0.1:8010"
    assert env["OLLAMA_BASE_URL"] == "http://127.0.0.1:11434"
    assert env["OLLAMA_MODEL"] == "qwen2.5vl"
    assert env["ELASTICSEARCH_SCHEME"] == "http"
    assert env["HUGGINGFACE_ENDPOINT"] == "https://hf-mirror.com"
    assert env["HUGGINGFACE_CACHE_DIR"] == "runtime/native/hf-cache"


def test_local_native_env_respects_explicit_neo4j_port_override():
    env = build_local_native_env({"NEO4J_PORT": "17687"})

    assert env["NEO4J_PORT"] == "17687"


def test_local_native_port_registry_matches_documented_stack():
    assert LOCAL_NATIVE_PORTS["backend"] == 8000
    assert LOCAL_NATIVE_PORTS["frontend"] == 3000
    assert LOCAL_NATIVE_PORTS["postgres"] == 5432
    assert LOCAL_NATIVE_PORTS["neo4j"] == 17687
    assert LOCAL_NATIVE_PORTS["redis"] == 6379
    assert LOCAL_NATIVE_PORTS["minio_api"] == 9000
    assert LOCAL_NATIVE_PORTS["elasticsearch"] == 9200
    assert LOCAL_NATIVE_PORTS["ollama"] == 11434
    assert LOCAL_NATIVE_PORTS["vlm_sidecar"] == 8010


def test_check_local_native_ports_honors_service_specific_overrides(monkeypatch):
    attempted_addresses = []

    class DummySocket:
        def settimeout(self, _timeout):
            return None

        def connect_ex(self, address):
            attempted_addresses.append(address)
            return 0

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    monkeypatch.setattr(socket, "socket", lambda *args, **kwargs: DummySocket())

    status = local_native.check_local_native_ports(
        services=("neo4j", "elasticsearch", "minio", "vlm_sidecar"),
        source={
            "NEO4J_HOST": "192.168.1.20",
            "NEO4J_PORT": "18687",
            "ELASTICSEARCH_HOST": "10.0.0.8",
            "ELASTICSEARCH_PORT": "19200",
            "MINIO_ENDPOINT": "10.0.0.7:9900",
            "RESEARCH_VLM_ENDPOINT": "http://127.0.0.9:9010",
        },
    )

    assert attempted_addresses == [
        ("192.168.1.20", 18687),
        ("10.0.0.8", 19200),
        ("10.0.0.7", 9900),
        ("127.0.0.9", 9010),
    ]
    assert status["neo4j"]["host"] == "192.168.1.20"
    assert status["elasticsearch"]["port"] == 19200


def test_collect_local_native_preflight_errors_includes_readiness_probes(monkeypatch):
    monkeypatch.setattr(
        local_native,
        "check_local_native_ports",
        lambda services, **kwargs: {
            "neo4j": {"host": "127.0.0.1", "port": 17687, "open": True},
            "elasticsearch": {"host": "127.0.0.1", "port": 9200, "open": True},
        },
    )
    monkeypatch.setattr(
        local_native,
        "probe_local_native_neo4j",
        lambda **kwargs: {"available": False, "error": "auth failed"},
    )
    monkeypatch.setattr(
        local_native,
        "probe_local_native_elasticsearch",
        lambda source=None: {"available": False, "error": "cluster not ready"},
    )

    errors = local_native.collect_local_native_preflight_errors(
        {
            "LOCAL_NATIVE_RUNTIME_ROOT": "runtime/native",
            "NEO4J_PASSWORD": "secret",
        },
        required_services=("neo4j", "elasticsearch"),
    )

    assert any("auth failed" in error for error in errors)
    assert any("cluster not ready" in error for error in errors)
