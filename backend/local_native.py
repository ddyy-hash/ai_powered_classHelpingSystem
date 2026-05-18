from __future__ import annotations

import os
import socket
from pathlib import Path
from typing import Dict, Iterable
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


LOCAL_NATIVE_PORTS = {
    "backend": 8000,
    "frontend": 3000,
    "postgres": 5432,
    "neo4j": 17687,
    "redis": 6379,
    "minio_api": 9000,
    "minio_console": 9001,
    "elasticsearch": 9200,
    "ollama": 11434,
    "vlm_sidecar": 8010,
}

LOCAL_NATIVE_CHECK_SEQUENCE = (
    "ports_and_processes",
    "backend_registry",
    "backend_runtime",
    "vlm_sidecar_health",
    "frontend_home",
    "sse_stream",
)

LOCAL_NATIVE_PREFLIGHT_SERVICES = (
    "postgres",
    "neo4j",
    "redis",
    "minio",
    "elasticsearch",
    "vlm_sidecar",
)


def _normalize_runtime_root(runtime_root: str | Path | None) -> Path:
    if runtime_root is None:
        return Path(__file__).resolve().parents[1] / "runtime" / "native"
    runtime_path = Path(runtime_root)
    return runtime_path if runtime_path.is_absolute() else Path(__file__).resolve().parents[1] / runtime_path


def build_local_native_env(source: Dict[str, str] | None = None) -> Dict[str, str]:
    env = dict(source or {})
    neo4j_port = str(env.get("NEO4J_PORT") or LOCAL_NATIVE_PORTS["neo4j"])
    runtime_root = env.get("LOCAL_NATIVE_RUNTIME_ROOT") or str(
        Path(__file__).resolve().parents[1] / "runtime" / "native"
    )
    env.update(
        {
            "HOST": env.get("HOST", "127.0.0.1"),
            "PORT": str(env.get("PORT") or LOCAL_NATIVE_PORTS["backend"]),
            "POSTGRES_HOST": env.get("POSTGRES_HOST", "127.0.0.1"),
            "POSTGRES_PORT": str(env.get("POSTGRES_PORT") or LOCAL_NATIVE_PORTS["postgres"]),
            "NEO4J_HOST": env.get("NEO4J_HOST", "127.0.0.1"),
            "NEO4J_PORT": neo4j_port,
            "REDIS_HOST": env.get("REDIS_HOST", "127.0.0.1"),
            "REDIS_PORT": str(env.get("REDIS_PORT") or LOCAL_NATIVE_PORTS["redis"]),
            "MINIO_ENDPOINT": env.get("MINIO_ENDPOINT", f"127.0.0.1:{LOCAL_NATIVE_PORTS['minio_api']}"),
            "ELASTICSEARCH_HOST": env.get("ELASTICSEARCH_HOST", "127.0.0.1"),
            "ELASTICSEARCH_PORT": str(env.get("ELASTICSEARCH_PORT") or LOCAL_NATIVE_PORTS["elasticsearch"]),
            "ELASTICSEARCH_SCHEME": env.get("ELASTICSEARCH_SCHEME", "http"),
            "RESEARCH_VLM_ENDPOINT": env.get(
                "RESEARCH_VLM_ENDPOINT",
                f"http://127.0.0.1:{LOCAL_NATIVE_PORTS['vlm_sidecar']}",
            ),
            "RESEARCH_VLM_MODEL": env.get("RESEARCH_VLM_MODEL", "Qwen/Qwen2.5-VL-7B-Instruct-AWQ"),
            "RESEARCH_VLM_TIMEOUT": env.get("RESEARCH_VLM_TIMEOUT", "30"),
            "RESEARCH_VLM_DEVICE_HINT": env.get("RESEARCH_VLM_DEVICE_HINT", "cuda"),
            "VLM_SIDECAR_ENGINE": env.get("VLM_SIDECAR_ENGINE", "ollama_native"),
            "OLLAMA_BASE_URL": env.get(
                "OLLAMA_BASE_URL",
                f"http://127.0.0.1:{LOCAL_NATIVE_PORTS['ollama']}",
            ),
            "OLLAMA_MODEL": env.get("OLLAMA_MODEL", "qwen2.5vl"),
            "HUGGINGFACE_ENDPOINT": env.get("HUGGINGFACE_ENDPOINT", "https://hf-mirror.com"),
            "HUGGINGFACE_CACHE_DIR": env.get("HUGGINGFACE_CACHE_DIR", "runtime/native/hf-cache"),
            "LOCAL_NATIVE_RUNTIME_ROOT": runtime_root,
            "KIMI_ASSIST_MODE": env.get("KIMI_ASSIST_MODE", "always"),
        }
    )
    return env


def is_local_native_mode(source: Dict[str, str] | None = None) -> bool:
    env = source or os.environ
    return bool((env.get("LOCAL_NATIVE_RUNTIME_ROOT") or "").strip())


def build_local_native_service_catalog(runtime_root: str | Path | None = None) -> Dict[str, Dict[str, object]]:
    normalized_root = _normalize_runtime_root(runtime_root)
    return {
        "postgres": {
            "display_name": "PostgreSQL",
            "port": LOCAL_NATIVE_PORTS["postgres"],
            "kind": "external",
            "download_url": None,
            "install_script": None,
            "next_step": "Reuse the existing Windows PostgreSQL service already listening on 127.0.0.1:5432.",
            "fix_action": "Start the PostgreSQL Windows service, or update POSTGRES_HOST/POSTGRES_PORT if your instance uses a different address.",
        },
        "neo4j": {
            "display_name": "Neo4j",
            "port": LOCAL_NATIVE_PORTS["neo4j"],
            "kind": "external",
            "download_url": "https://neo4j.com/download/",
            "install_script": None,
            "runtime_dir": str(normalized_root / "neo4j"),
            "next_step": f"Run the local Windows Neo4j bolt endpoint on bolt://127.0.0.1:{LOCAL_NATIVE_PORTS['neo4j']}.",
            "fix_action": f"Start Neo4j on bolt port {LOCAL_NATIVE_PORTS['neo4j']}, or update backend/.env.local-native with the correct host and port before booting the backend.",
        },
        "redis": {
            "display_name": "Redis (Memurai)",
            "port": LOCAL_NATIVE_PORTS["redis"],
            "kind": "native_dependency",
            "download_url": "https://redis.io/learn/howtos/how-to-run-redis-on-windows-natively-with-memurai/",
            "install_script": str(Path("scripts") / "windows" / "install_memurai.ps1"),
            "next_step": "Install Memurai Developer, start the Memurai service, then confirm 127.0.0.1:6379 is reachable.",
            "fix_action": "Install or start Memurai for native Windows Redis compatibility on port 6379.",
        },
        "minio": {
            "display_name": "MinIO",
            "port": LOCAL_NATIVE_PORTS["minio_api"],
            "kind": "native_dependency",
            "download_url": "https://dl.min.io/server/minio/release/windows-amd64/archive/",
            "install_script": str(Path("scripts") / "windows" / "install_minio.ps1"),
            "runtime_dir": str(normalized_root / "minio"),
            "next_step": "Download minio.exe and mc.exe, then launch MinIO with --address :9000 and --console-address :9001.",
            "fix_action": "Install MinIO into runtime/native/minio and start the API on 9000 plus the console on 9001.",
        },
        "elasticsearch": {
            "display_name": "Elasticsearch",
            "port": LOCAL_NATIVE_PORTS["elasticsearch"],
            "kind": "native_dependency",
            "download_url": "https://www.elastic.co/guide/en/elasticsearch/reference/8.19/zip-windows.html",
            "install_script": str(Path("scripts") / "windows" / "install_elasticsearch.ps1"),
            "runtime_dir": str(normalized_root / "elasticsearch"),
            "next_step": "Extract the official Windows .zip, then run elasticsearch.bat with the bundled JDK.",
            "fix_action": "Install Elasticsearch under runtime/native/elasticsearch and ensure it listens on 9200 before backend startup.",
        },
        "ollama": {
            "display_name": "Ollama",
            "port": LOCAL_NATIVE_PORTS["ollama"],
            "kind": "native_dependency",
            "download_url": "https://ollama.com/download/OllamaSetup.exe",
            "install_script": str(Path("scripts") / "windows" / "install_ollama.ps1"),
            "runtime_dir": str(normalized_root / "ollama"),
            "next_step": "Run the installer, start ollama serve, then execute ollama pull qwen2.5vl.",
            "fix_action": "Install Ollama for Windows, start the local API on 11434, and pull qwen2.5vl before launching the sidecar.",
        },
        "vlm_sidecar": {
            "display_name": "VLM sidecar",
            "port": LOCAL_NATIVE_PORTS["vlm_sidecar"],
            "kind": "managed_app",
            "download_url": None,
            "install_script": None,
            "next_step": "Start the FastAPI sidecar on http://127.0.0.1:8010 after Ollama is ready.",
            "fix_action": "Start the VLM sidecar after Ollama and qwen2.5vl are available locally.",
        },
        "backend": {
            "display_name": "Backend",
            "port": LOCAL_NATIVE_PORTS["backend"],
            "kind": "managed_app",
            "download_url": None,
            "install_script": None,
            "next_step": "Launch FastAPI from backend/ on 127.0.0.1:8000.",
            "fix_action": "Start uvicorn main:app on 127.0.0.1:8000 after the native dependencies pass preflight.",
        },
        "frontend": {
            "display_name": "Frontend",
            "port": LOCAL_NATIVE_PORTS["frontend"],
            "kind": "managed_app",
            "download_url": None,
            "install_script": None,
            "next_step": "Run cd frontend && npm run dev -- --host 127.0.0.1 --port 3000.",
            "fix_action": "Start the Vue + Vite app from frontend/ on 127.0.0.1:3000.",
        },
    }


def build_local_native_check_targets(
    api_base_url: str | None = None,
    frontend_url: str | None = None,
) -> list[dict[str, object]]:
    api_base = (api_base_url or f"http://127.0.0.1:{LOCAL_NATIVE_PORTS['backend']}/api").rstrip("/")
    frontend_base = (frontend_url or f"http://127.0.0.1:{LOCAL_NATIVE_PORTS['frontend']}").rstrip("/")
    return [
        {"name": "ports_and_processes", "label": "Ports and process bindings"},
        {
            "name": "backend_registry",
            "label": "Backend research registry",
            "url": f"{api_base}/v1/knowledge/research/registry",
            "method": "GET",
        },
        {
            "name": "backend_runtime",
            "label": "Backend research runtime",
            "url": f"{api_base}/v1/knowledge/research/runtime?query=请总结这一章的重点和整体知识结构",
            "method": "GET",
        },
        {
            "name": "vlm_sidecar_health",
            "label": "VLM sidecar health",
            "url": f"http://127.0.0.1:{LOCAL_NATIVE_PORTS['vlm_sidecar']}/health",
            "method": "GET",
        },
        {
            "name": "frontend_home",
            "label": "Frontend home",
            "url": frontend_base,
            "method": "GET",
        },
        {
            "name": "sse_stream",
            "label": "Chat SSE stream",
            "url": f"{api_base}/v1/chat/message/stream",
            "method": "POST",
            "json": {
                "message": "请简单解释多态",
                "student_id": "local-native-check",
                "session_id": "local-native-check",
                "mode": "general",
                "thinking": False,
            },
        },
    ]


def build_local_native_preflight_errors(
    status: Dict[str, Dict[str, object]],
    *,
    runtime_root: str | Path | None = None,
    required_services: Iterable[str] = LOCAL_NATIVE_PREFLIGHT_SERVICES,
) -> list[str]:
    catalog = build_local_native_service_catalog(runtime_root)
    errors: list[str] = []
    for service_name in required_services:
        details = status.get(service_name, {})
        if details.get("open"):
            continue
        metadata = catalog[service_name]
        service_port = details.get("port", metadata["port"])
        errors.append(
            f"{metadata['display_name']} is required on 127.0.0.1:{service_port}. {metadata['fix_action']}"
        )
    return errors


def _resolve_service_target(
    service_name: str,
    env: Dict[str, str],
    default_host: str,
) -> tuple[str, int]:
    if service_name == "postgres":
        return env.get("POSTGRES_HOST", default_host), int(env.get("POSTGRES_PORT", LOCAL_NATIVE_PORTS["postgres"]))
    if service_name == "neo4j":
        return env.get("NEO4J_HOST", default_host), int(env.get("NEO4J_PORT", LOCAL_NATIVE_PORTS["neo4j"]))
    if service_name == "redis":
        return env.get("REDIS_HOST", default_host), int(env.get("REDIS_PORT", LOCAL_NATIVE_PORTS["redis"]))
    if service_name == "minio":
        default_minio_endpoint = f"{default_host}:{LOCAL_NATIVE_PORTS['minio_api']}"
        parsed = urlsplit(f"http://{env.get('MINIO_ENDPOINT', default_minio_endpoint)}")
        return parsed.hostname or default_host, parsed.port or LOCAL_NATIVE_PORTS["minio_api"]
    if service_name == "elasticsearch":
        return env.get("ELASTICSEARCH_HOST", default_host), int(
            env.get("ELASTICSEARCH_PORT", LOCAL_NATIVE_PORTS["elasticsearch"])
        )
    if service_name == "vlm_sidecar":
        parsed = urlsplit(env.get("RESEARCH_VLM_ENDPOINT", f"http://{default_host}:{LOCAL_NATIVE_PORTS['vlm_sidecar']}"))
        return parsed.hostname or default_host, parsed.port or LOCAL_NATIVE_PORTS["vlm_sidecar"]
    if service_name == "backend":
        return env.get("HOST", default_host), int(env.get("PORT", LOCAL_NATIVE_PORTS["backend"]))
    return default_host, int(build_local_native_service_catalog()[service_name]["port"])


def check_local_native_ports(
    services: Iterable[str] = LOCAL_NATIVE_PREFLIGHT_SERVICES,
    *,
    host: str | None = None,
    source: Dict[str, str] | None = None,
) -> Dict[str, Dict[str, object]]:
    env = build_local_native_env(source)
    default_host = host or env.get("HOST", "127.0.0.1")
    result: Dict[str, Dict[str, object]] = {}
    for service_name in services:
        service_host, port = _resolve_service_target(service_name, env, default_host)
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.6)
            is_open = sock.connect_ex((service_host, port)) == 0
        result[service_name] = {"host": service_host, "port": port, "open": is_open}
    return result


def probe_local_native_neo4j(
    *,
    host: str = "127.0.0.1",
    port: int = LOCAL_NATIVE_PORTS["neo4j"],
    user: str = "neo4j",
    password: str | None = None,
) -> Dict[str, object]:
    try:
        from neo4j import GraphDatabase
    except Exception:
        return {"available": False, "error": "neo4j_driver_unavailable"}

    if not password:
        return {"available": False, "error": "neo4j_password_missing"}

    try:
        driver = GraphDatabase.driver(f"bolt://{host}:{port}", auth=(user, password))
        with driver.session() as session:
            session.run("RETURN 1").consume()
        driver.close()
        return {"available": True}
    except Exception as exc:
        return {"available": False, "error": str(exc)}


def probe_local_native_elasticsearch(source: Dict[str, str] | None = None) -> Dict[str, object]:
    env = build_local_native_env(source)
    scheme = (env.get("ELASTICSEARCH_SCHEME") or "http").strip().lower() or "http"
    host = env.get("ELASTICSEARCH_HOST", "127.0.0.1")
    port = int(env.get("ELASTICSEARCH_PORT", LOCAL_NATIVE_PORTS["elasticsearch"]))
    url = f"{scheme}://{host}:{port}/_cluster/health"
    request = Request(url, headers={"Accept": "application/json"})

    try:
        with urlopen(request, timeout=2) as response:
            if 200 <= getattr(response, "status", 200) < 300:
                return {"available": True}
            return {"available": False, "error": f"http_status_{getattr(response, 'status', 'unknown')}"}
    except Exception as exc:
        return {"available": False, "error": str(exc)}


def collect_local_native_preflight_errors(
    source: Dict[str, str] | None = None,
    *,
    required_services: Iterable[str] = LOCAL_NATIVE_PREFLIGHT_SERVICES,
) -> list[str]:
    env = build_local_native_env(source)
    status = check_local_native_ports(required_services, source=env)
    errors = build_local_native_preflight_errors(
        status,
        runtime_root=env.get("LOCAL_NATIVE_RUNTIME_ROOT"),
        required_services=required_services,
    )

    neo4j_status = status.get("neo4j", {})
    if neo4j_status.get("open"):
        neo4j_probe = probe_local_native_neo4j(
            host=env.get("NEO4J_HOST", "127.0.0.1"),
            port=int(env.get("NEO4J_PORT", LOCAL_NATIVE_PORTS["neo4j"])),
            user=env.get("NEO4J_USER", "neo4j"),
            password=env.get("NEO4J_PASSWORD"),
        )
        if not neo4j_probe.get("available"):
            errors.append(
                "Neo4j bolt endpoint is reachable but not ready on "
                f"{env.get('NEO4J_HOST', '127.0.0.1')}:{env.get('NEO4J_PORT', LOCAL_NATIVE_PORTS['neo4j'])}. "
                f"Probe error: {neo4j_probe.get('error', 'unknown')}."
            )

    elasticsearch_status = status.get("elasticsearch", {})
    if elasticsearch_status.get("open"):
        es_probe = probe_local_native_elasticsearch(env)
        if not es_probe.get("available"):
            scheme = (env.get("ELASTICSEARCH_SCHEME") or "http").strip().lower() or "http"
            errors.append(
                "Elasticsearch endpoint is reachable but not ready on "
                f"{scheme}://{env.get('ELASTICSEARCH_HOST', '127.0.0.1')}:{env.get('ELASTICSEARCH_PORT', LOCAL_NATIVE_PORTS['elasticsearch'])}. "
                f"Probe error: {es_probe.get('error', 'unknown')}."
            )

    return errors
