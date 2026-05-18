#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit, urlunsplit


ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from local_native import (
    LOCAL_NATIVE_CHECK_SEQUENCE,
    LOCAL_NATIVE_PORTS,
    build_local_native_check_targets,
    build_local_native_env,
    build_local_native_preflight_errors,
    build_local_native_service_catalog,
    probe_local_native_neo4j,
)


try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


SERVICE_ORDER = (
    "postgres",
    "neo4j",
    "redis",
    "minio",
    "elasticsearch",
    "ollama",
    "vlm_sidecar",
    "backend",
    "frontend",
)

PID_MANAGED_SERVICES = (
    "neo4j",
    "redis",
    "minio",
    "elasticsearch",
    "ollama",
    "vlm_sidecar",
    "backend",
    "frontend",
)


def resolve_runtime_root(env: dict[str, str]) -> Path:
    runtime_root = Path(env["LOCAL_NATIVE_RUNTIME_ROOT"])
    return runtime_root if runtime_root.is_absolute() else ROOT_DIR / runtime_root


def load_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def ensure_runtime_dirs(env: dict[str, str]) -> Path:
    runtime_root = resolve_runtime_root(env)
    for name in ["neo4j", "redis", "minio", "elasticsearch", "ollama", "logs", "data", "pids"]:
        (runtime_root / name).mkdir(parents=True, exist_ok=True)
    return runtime_root


def is_port_open(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.6)
        return sock.connect_ex((host, port)) == 0


def find_command(candidates: list[str]) -> str | None:
    import shutil

    for item in candidates:
        path = shutil.which(item)
        if path:
            return path
    return None


def _find_first_existing(paths: list[Path]) -> str | None:
    for path in paths:
        if path.exists():
            return str(path)
    return None


def find_service_command(service_name: str, runtime_root: Path) -> str | None:
    if service_name == "neo4j":
        candidates = sorted((runtime_root / "neo4j").rglob("bin/neo4j.bat"))
        return str(candidates[0]) if candidates else None
    if service_name == "redis":
        return find_command(["memurai-cli", "memurai", "redis-server", "redis-server.exe"]) or _find_first_existing(
            [
                runtime_root / "redis" / "redis-server.exe",
                runtime_root / "redis" / "memurai.exe",
                runtime_root / "redis" / "memurai_pkg" / "tools" / "memurai.exe",
                runtime_root / "redis" / "memurai_pkg" / "tools" / "memurai-cli.exe",
            ]
        )
    if service_name == "minio":
        return find_command(["minio", "minio.exe"]) or _find_first_existing([runtime_root / "minio" / "minio.exe"])
    if service_name == "elasticsearch":
        from_env = os.environ.get("ELASTICSEARCH_HOME", "").strip()
        env_candidate = Path(from_env) / "bin" / "elasticsearch.bat" if from_env else None
        if env_candidate and env_candidate.exists():
            return str(env_candidate)
        path_cmd = find_command(["elasticsearch", "elasticsearch.bat"])
        if path_cmd:
            return path_cmd
        candidates = sorted((runtime_root / "elasticsearch").rglob("elasticsearch.bat"))
        return str(candidates[0]) if candidates else None
    if service_name == "ollama":
        return find_command(["ollama", "ollama.exe"]) or _find_first_existing(
            [
                runtime_root / "ollama" / "ollama.exe",
                runtime_root / "ollama" / "portable" / "ollama.exe",
            ]
        )
    if service_name == "frontend":
        return find_command(["npm", "npm.cmd"])
    return None


def find_listening_pid(port: int) -> int | None:
    result = subprocess.run(
        ["netstat", "-ano", "-p", "tcp"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
        check=False,
    )
    if result.returncode != 0:
        return None

    target_suffix = f":{port}"
    for raw_line in result.stdout.splitlines():
        line = raw_line.strip()
        if not line or "LISTENING" not in line:
            continue
        columns = line.split()
        if len(columns) < 5:
            continue
        local_address = columns[1]
        state = columns[3]
        pid = columns[4]
        if state.upper() != "LISTENING":
            continue
        if local_address.endswith(target_suffix):
            try:
                return int(pid)
            except ValueError:
                return None
    return None


def build_status(env: dict[str, str]) -> dict[str, dict[str, object]]:
    runtime_root = resolve_runtime_root(env)
    catalog = build_local_native_service_catalog(runtime_root)
    status: dict[str, dict[str, object]] = {}
    for service_name in SERVICE_ORDER:
        metadata = catalog[service_name]
        port = int(metadata["port"])
        open_now = is_port_open(port)
        status[service_name] = {
            "port": port,
            "open": open_now,
            "pid": find_listening_pid(port) if open_now else None,
        }
        command = find_service_command(service_name, runtime_root)
        if command:
            status[service_name]["command"] = command
        if service_name == "minio":
            status[service_name]["console_port"] = LOCAL_NATIVE_PORTS["minio_console"]
            status[service_name]["console_open"] = is_port_open(LOCAL_NATIVE_PORTS["minio_console"])
            status[service_name]["runtime_dir"] = str(runtime_root / "minio")
        if service_name == "neo4j":
            probe = probe_local_native_neo4j(
                host=env.get("NEO4J_HOST", "127.0.0.1"),
                port=int(env.get("NEO4J_PORT", LOCAL_NATIVE_PORTS["neo4j"])),
                user=env.get("NEO4J_USER", "neo4j"),
                password=env.get("NEO4J_PASSWORD"),
            )
            status[service_name]["bolt_ready"] = bool(probe.get("available"))
            if not probe.get("available"):
                status[service_name]["error"] = probe.get("error")
    return status


def build_prepare_report(env: dict[str, str], runtime_root: Path, status: dict[str, dict[str, object]]) -> dict[str, object]:
    catalog = build_local_native_service_catalog(runtime_root)
    services: dict[str, dict[str, object]] = {}
    for service_name in SERVICE_ORDER:
        metadata = catalog[service_name]
        current = status.get(service_name, {})
        command = current.get("command")
        installed = metadata["kind"] == "external" or bool(command)
        if service_name == "neo4j" and current.get("open") and current.get("bolt_ready") is False:
            state = "invalid_endpoint"
        elif current.get("open"):
            state = "running"
        elif metadata["kind"] == "native_dependency" and not installed:
            state = "missing"
        else:
            state = "not_running"

        services[service_name] = {
            "display_name": metadata["display_name"],
            "port": metadata["port"],
            "status": state,
            "running": bool(current.get("open")),
            "installed": installed,
            "pid": current.get("pid"),
            "command": command,
            "download_url": metadata.get("download_url"),
            "install_script": metadata.get("install_script"),
            "next_step": metadata.get("next_step"),
            "fix_action": f"{metadata['fix_action']} Current port: 127.0.0.1:{metadata['port']}.",
        }
        if service_name == "neo4j":
            services[service_name]["bolt_ready"] = bool(current.get("bolt_ready"))
            if current.get("error"):
                services[service_name]["error"] = current.get("error")
                services[service_name]["fix_action"] += f" Probe error: {current['error']}."
        if metadata.get("runtime_dir"):
            services[service_name]["runtime_dir"] = metadata["runtime_dir"]
        if service_name == "minio":
            services[service_name]["console_port"] = LOCAL_NATIVE_PORTS["minio_console"]
            services[service_name]["console_open"] = bool(current.get("console_open"))

    return {
        "env_file": str(BACKEND_DIR / ".env.local-native"),
        "runtime_root": str(runtime_root),
        "check_order": list(LOCAL_NATIVE_CHECK_SEQUENCE),
        "services": services,
    }


def build_check_targets() -> list[dict[str, object]]:
    return build_local_native_check_targets()


def collect_service_errors(report: dict[str, object], required_services: tuple[str, ...]) -> list[str]:
    services = report["services"]
    errors: list[str] = []
    for service_name in required_services:
        details = services[service_name]
        if details["status"] == "running":
            continue
        errors.append(
            f"{details['display_name']} is {details['status']} on 127.0.0.1:{details['port']}. {details['fix_action']}"
        )
    return errors


def run_checked(command: list[str], cwd: Path | None = None, env: dict[str, str] | None = None) -> None:
    subprocess.run(command, cwd=cwd or ROOT_DIR, check=True, env=env)


def pid_file_for(runtime_root: Path, service_name: str) -> Path:
    return runtime_root / "pids" / f"{service_name}.pid"


def spawn_background(
    command: list[str],
    *,
    cwd: Path,
    logfile: Path,
    env: dict[str, str],
    pidfile: Path,
) -> int:
    logfile.parent.mkdir(parents=True, exist_ok=True)
    pidfile.parent.mkdir(parents=True, exist_ok=True)
    with open(logfile, "ab") as handle:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdout=handle,
            stderr=handle,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
    pidfile.write_text(str(process.pid), encoding="utf-8")
    return process.pid


def spawn_windows_console_script(
    script_path: Path,
    *,
    cwd: Path,
    pidfile: Path,
) -> int:
    command = (
        f"$p = Start-Process -FilePath 'cmd.exe' "
        f"-ArgumentList '/k', '\"{script_path}\"' "
        f"-WorkingDirectory '{cwd}' -PassThru; "
        f"Write-Output $p.Id"
    )
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command", command],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"Failed to launch console script: {script_path}")

    pid_text = (result.stdout or "").strip().splitlines()
    pid = int(pid_text[-1])
    pidfile.parent.mkdir(parents=True, exist_ok=True)
    pidfile.write_text(str(pid), encoding="utf-8")
    return pid


def _read_pid(pidfile: Path) -> int | None:
    if not pidfile.exists():
        return None
    try:
        return int(pidfile.read_text(encoding="utf-8").strip())
    except ValueError:
        return None


def _remove_pidfile(pidfile: Path) -> None:
    if pidfile.exists():
        pidfile.unlink()


def _terminate_pid(pid: int) -> bool:
    if sys.platform == "win32":
        result = subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            check=False,
        )
        return result.returncode == 0
    try:
        os.kill(pid, 15)
        return True
    except OSError:
        return False


def stop_recorded_process(runtime_root: Path, service_name: str) -> dict[str, object]:
    pidfile = pid_file_for(runtime_root, service_name)
    pid = _read_pid(pidfile)
    if pid is None:
        return {"service": service_name, "status": "not_managed"}

    stopped = _terminate_pid(pid)
    _remove_pidfile(pidfile)
    return {
        "service": service_name,
        "status": "stopped" if stopped else "not_running",
        "pid": pid,
    }


def _wait_port(port: int, seconds: int = 45) -> bool:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if is_port_open(port):
            return True
        time.sleep(2)
    return False


def _start_windows_service(service_name: str) -> bool:
    command = (
        f"$svc = Get-Service -Name '{service_name}' -ErrorAction SilentlyContinue; "
        f"if ($svc) {{ Start-Service -Name '{service_name}' -ErrorAction Stop; exit 0 }}; exit 1"
    )
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command", command],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
        check=False,
    )
    return result.returncode == 0


def _raise_service_error(env: dict[str, str], runtime_root: Path, service_name: str) -> None:
    report = build_prepare_report(env, runtime_root, build_status(env))
    details = report["services"][service_name]
    raise RuntimeError(
        f"{details['display_name']} failed preflight on 127.0.0.1:{details['port']}. {details['fix_action']}"
    )


def _find_neo4j_home(runtime_root: Path) -> Path | None:
    command = find_service_command("neo4j", runtime_root)
    if not command:
        return None
    return Path(command).parent.parent


def _find_java_home(runtime_root: Path) -> Path | None:
    candidates: list[Path] = []
    for value in (os.environ.get("ES_JAVA_HOME"),):
        if value:
            candidates.append(Path(value))
    candidates.append(Path(r"C:\Program Files\Elastic\Elasticsearch\7.16.3\jdk"))

    elasticsearch = find_service_command("elasticsearch", runtime_root)
    if elasticsearch:
        candidates.append(Path(elasticsearch).parent.parent / "jdk")
    if os.environ.get("JAVA_HOME"):
        candidates.append(Path(os.environ["JAVA_HOME"]))

    seen: set[str] = set()
    for candidate in candidates:
        normalized = str(candidate).lower()
        if normalized in seen:
            continue
        seen.add(normalized)
        if (candidate / "bin" / "java.exe").exists():
            return candidate
    return None


def _wait_neo4j_ready(env: dict[str, str], seconds: int = 60) -> bool:
    deadline = time.time() + seconds
    host = env.get("NEO4J_HOST", "127.0.0.1")
    port = int(env.get("NEO4J_PORT", LOCAL_NATIVE_PORTS["neo4j"]))
    user = env.get("NEO4J_USER", "neo4j")
    password = env.get("NEO4J_PASSWORD")

    while time.time() < deadline:
        if is_port_open(port):
            probe = probe_local_native_neo4j(host=host, port=port, user=user, password=password)
            if probe.get("available"):
                return True
        time.sleep(2)
    return False


def _start_neo4j(env: dict[str, str], runtime_root: Path) -> None:
    if _wait_neo4j_ready(env, 2):
        return

    neo4j_home = _find_neo4j_home(runtime_root)
    if not neo4j_home:
        _raise_service_error(env, runtime_root, "neo4j")

    supervisor_script = ROOT_DIR / "scripts" / "windows" / "run_neo4j_supervisor.py"
    if not supervisor_script.exists():
        raise RuntimeError(f"Neo4j supervisor script is missing: {supervisor_script}")

    neo4j_env = os.environ.copy()
    neo4j_env.update(env)
    neo4j_env["NEO4J_HOME"] = str(neo4j_home)
    java_home = _find_java_home(runtime_root)
    if java_home:
        neo4j_env["JAVA_HOME"] = str(java_home)
        neo4j_env["PATH"] = str(java_home / "bin") + ";" + neo4j_env.get("PATH", "")

    spawn_background(
        [
            sys.executable,
            str(supervisor_script),
            "--neo4j-home",
            str(neo4j_home),
            "--child-log",
            str(runtime_root / "logs" / "neo4j-console.log"),
            "--child-pid-file",
            str(pid_file_for(runtime_root, "neo4j-child")),
        ],
        cwd=ROOT_DIR,
        logfile=runtime_root / "logs" / "neo4j-supervisor.log",
        env=neo4j_env,
        pidfile=pid_file_for(runtime_root, "neo4j"),
    )
    if not _wait_neo4j_ready(env, 65):
        _raise_service_error(env, runtime_root, "neo4j")


def _start_redis(env: dict[str, str], runtime_root: Path) -> None:
    if is_port_open(LOCAL_NATIVE_PORTS["redis"]):
        return
    if _start_windows_service("Memurai") and _wait_port(LOCAL_NATIVE_PORTS["redis"], 10):
        return

    redis_server = find_service_command("redis", runtime_root)
    if redis_server:
        memurai_conf = runtime_root / "redis" / "memurai-local.conf"
        if Path(redis_server).name.lower().startswith("memurai"):
            console_script = ROOT_DIR / "scripts" / "windows" / "start_memurai_local.cmd"
            if console_script.exists() and memurai_conf.exists():
                spawn_windows_console_script(
                    console_script,
                    cwd=ROOT_DIR,
                    pidfile=pid_file_for(runtime_root, "redis"),
                )
                if _wait_port(LOCAL_NATIVE_PORTS["redis"], 20):
                    return
            else:
                redis_command = [redis_server]
                if memurai_conf.exists():
                    redis_command.append(str(memurai_conf))
                spawn_background(
                    redis_command,
                    cwd=ROOT_DIR,
                    logfile=runtime_root / "logs" / "redis.log",
                    env=os.environ.copy(),
                    pidfile=pid_file_for(runtime_root, "redis"),
                )
                if _wait_port(LOCAL_NATIVE_PORTS["redis"], 20):
                    return
        else:
            spawn_background(
                [redis_server],
                cwd=ROOT_DIR,
                logfile=runtime_root / "logs" / "redis.log",
                env=os.environ.copy(),
                pidfile=pid_file_for(runtime_root, "redis"),
            )
            if _wait_port(LOCAL_NATIVE_PORTS["redis"], 20):
                return

    _raise_service_error(env, runtime_root, "redis")


def _start_minio(env: dict[str, str], runtime_root: Path) -> None:
    if is_port_open(LOCAL_NATIVE_PORTS["minio_api"]):
        return
    minio = find_service_command("minio", runtime_root)
    if not minio:
        _raise_service_error(env, runtime_root, "minio")

    data_dir = runtime_root / "data" / "minio"
    data_dir.mkdir(parents=True, exist_ok=True)
    minio_env = os.environ.copy()
    minio_env.update(
        {
            "MINIO_ROOT_USER": env.get("MINIO_ACCESS_KEY", "minioadmin"),
            "MINIO_ROOT_PASSWORD": env.get("MINIO_SECRET_KEY", "minioadmin"),
        }
    )
    spawn_background(
        [minio, "server", str(data_dir), "--address", ":9000", "--console-address", ":9001"],
        cwd=ROOT_DIR,
        logfile=runtime_root / "logs" / "minio.log",
        env=minio_env,
        pidfile=pid_file_for(runtime_root, "minio"),
    )
    if not _wait_port(LOCAL_NATIVE_PORTS["minio_api"], 20):
        _raise_service_error(env, runtime_root, "minio")


def _start_elasticsearch(env: dict[str, str], runtime_root: Path) -> None:
    if is_port_open(LOCAL_NATIVE_PORTS["elasticsearch"]):
        return
    elasticsearch = find_service_command("elasticsearch", runtime_root)
    if not elasticsearch:
        _raise_service_error(env, runtime_root, "elasticsearch")

    es_env = os.environ.copy()
    es_env.setdefault("ES_JAVA_OPTS", "-Xms1g -Xmx1g")
    spawn_background(
        ["cmd", "/c", elasticsearch],
        cwd=Path(elasticsearch).parent.parent,
        logfile=runtime_root / "logs" / "elasticsearch.log",
        env=es_env,
        pidfile=pid_file_for(runtime_root, "elasticsearch"),
    )
    if not _wait_port(LOCAL_NATIVE_PORTS["elasticsearch"], 45):
        _raise_service_error(env, runtime_root, "elasticsearch")


def _start_ollama(env: dict[str, str], runtime_root: Path) -> None:
    ollama = find_service_command("ollama", runtime_root)
    if not ollama:
        _raise_service_error(env, runtime_root, "ollama")

    if not is_port_open(LOCAL_NATIVE_PORTS["ollama"]):
        spawn_background(
            [ollama, "serve"],
            cwd=ROOT_DIR,
            logfile=runtime_root / "logs" / "ollama.log",
            env=os.environ.copy(),
            pidfile=pid_file_for(runtime_root, "ollama"),
        )
        if not _wait_port(LOCAL_NATIVE_PORTS["ollama"], 20):
            _raise_service_error(env, runtime_root, "ollama")

    run_checked([ollama, "pull", env["OLLAMA_MODEL"]], cwd=ROOT_DIR, env=os.environ.copy())


def _start_vlm_sidecar(env: dict[str, str], runtime_root: Path) -> None:
    if is_port_open(LOCAL_NATIVE_PORTS["vlm_sidecar"]):
        return
    sidecar_env = os.environ.copy()
    sidecar_env.update(env)
    spawn_background(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "services.knowledge.vlm.sidecar_app:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(LOCAL_NATIVE_PORTS["vlm_sidecar"]),
        ],
        cwd=BACKEND_DIR,
        logfile=runtime_root / "logs" / "vlm-sidecar.log",
        env=sidecar_env,
        pidfile=pid_file_for(runtime_root, "vlm_sidecar"),
    )
    if not _wait_port(LOCAL_NATIVE_PORTS["vlm_sidecar"], 20):
        _raise_service_error(env, runtime_root, "vlm_sidecar")


def _start_backend(env: dict[str, str], runtime_root: Path) -> None:
    if is_port_open(LOCAL_NATIVE_PORTS["backend"]):
        return
    backend_env = os.environ.copy()
    backend_env.update(env)
    spawn_background(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(LOCAL_NATIVE_PORTS["backend"]),
        ],
        cwd=BACKEND_DIR,
        logfile=runtime_root / "logs" / "backend.log",
        env=backend_env,
        pidfile=pid_file_for(runtime_root, "backend"),
    )
    if not _wait_port(LOCAL_NATIVE_PORTS["backend"], 25):
        _raise_service_error(env, runtime_root, "backend")


def _start_frontend(env: dict[str, str], runtime_root: Path) -> None:
    if is_port_open(LOCAL_NATIVE_PORTS["frontend"]):
        return
    npm = find_service_command("frontend", runtime_root)
    if not npm:
        _raise_service_error(env, runtime_root, "frontend")

    frontend_env = os.environ.copy()
    spawn_background(
        ["cmd", "/c", npm, "run", "dev", "--", "--host", "127.0.0.1", "--port", str(LOCAL_NATIVE_PORTS["frontend"])],
        cwd=FRONTEND_DIR,
        logfile=runtime_root / "logs" / "frontend.log",
        env=frontend_env,
        pidfile=pid_file_for(runtime_root, "frontend"),
    )
    if not _wait_port(LOCAL_NATIVE_PORTS["frontend"], 35):
        _raise_service_error(env, runtime_root, "frontend")


def write_env_file(target: Path, env: dict[str, str]) -> None:
    lines = [f"{key}={value}" for key, value in sorted(env.items())]
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _assert_services_ready(env: dict[str, str], runtime_root: Path, required_services: tuple[str, ...]) -> None:
    report = build_prepare_report(env, runtime_root, build_status(env))
    errors = collect_service_errors(report, required_services)
    if errors:
        raise SystemExit("\n".join(errors))


def cmd_prepare(env_file: Path) -> int:
    source_env = load_env_file(env_file) if env_file.exists() else {}
    env = build_local_native_env(source_env)
    runtime_root = ensure_runtime_dirs(env)
    target_env = BACKEND_DIR / ".env.local-native"
    write_env_file(target_env, env)

    report = build_prepare_report(env, runtime_root, build_status(env))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def cmd_up(env_file: Path) -> int:
    source_env = load_env_file(env_file) if env_file.exists() else {}
    env = build_local_native_env(source_env)
    runtime_root = ensure_runtime_dirs(env)
    write_env_file(BACKEND_DIR / ".env.local-native", env)

    _assert_services_ready(env, runtime_root, ("postgres",))
    _start_neo4j(env, runtime_root)
    _assert_services_ready(env, runtime_root, ("postgres", "neo4j"))

    _start_redis(env, runtime_root)
    _start_minio(env, runtime_root)
    _start_elasticsearch(env, runtime_root)
    _start_ollama(env, runtime_root)
    _start_vlm_sidecar(env, runtime_root)

    dependency_errors = build_local_native_preflight_errors(build_status(env), runtime_root=runtime_root)
    if dependency_errors:
        raise SystemExit("\n".join(dependency_errors))

    _start_backend(env, runtime_root)
    _start_frontend(env, runtime_root)
    _assert_services_ready(env, runtime_root, ("backend", "frontend"))

    report = build_prepare_report(env, runtime_root, build_status(env))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def cmd_status(env_file: Path) -> int:
    source_env = load_env_file(env_file) if env_file.exists() else {}
    env = build_local_native_env(source_env)
    runtime_root = ensure_runtime_dirs(env)
    report = build_prepare_report(env, runtime_root, build_status(env))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def _fetch_http_json_or_text(url: str, method: str = "GET", payload: dict[str, Any] | None = None) -> Any:
    parts = urlsplit(url)
    encoded_url = urlunsplit(
        (
            parts.scheme,
            parts.netloc,
            quote(parts.path, safe="/:"),
            quote(parts.query, safe="=&?/:"),
            quote(parts.fragment, safe=""),
        )
    )
    body = None
    headers: dict[str, str] = {}
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(encoded_url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(request, timeout=45) as response:
        text = response.read().decode("utf-8", errors="replace")
        if "application/json" in response.headers.get("Content-Type", ""):
            return json.loads(text)
        return text


def _check_sse_stream(target: dict[str, object]) -> dict[str, object]:
    payload = target.get("json")
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        target["url"],
        data=body,
        headers={"Content-Type": "application/json"} if payload is not None else {},
        method=str(target.get("method", "GET")),
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        content_type = response.headers.get("Content-Type", "")
        preview = response.read(512).decode("utf-8", errors="replace")
    if "text/event-stream" not in content_type:
        raise RuntimeError(f"Unexpected stream content-type: {content_type}")
    if not preview.strip():
        raise RuntimeError("SSE endpoint returned no streamed payload")
    return {"content_type": content_type, "preview": preview}


def cmd_check(env_file: Path) -> int:
    source_env = load_env_file(env_file) if env_file.exists() else {}
    env = build_local_native_env(source_env)
    runtime_root = ensure_runtime_dirs(env)
    status = build_status(env)
    report = build_prepare_report(env, runtime_root, status)
    steps: list[dict[str, object]] = []

    port_errors = collect_service_errors(
        report,
        ("postgres", "neo4j", "redis", "minio", "elasticsearch", "ollama", "vlm_sidecar", "backend", "frontend"),
    )
    steps.append(
        {
            "name": "ports_and_processes",
            "ok": not port_errors,
            "details": report["services"],
            "errors": port_errors,
        }
    )

    for target in build_check_targets()[1:]:
        try:
            if target["name"] == "sse_stream":
                result = _check_sse_stream(target)
            else:
                result = _fetch_http_json_or_text(
                    str(target["url"]),
                    method=str(target.get("method", "GET")),
                    payload=target.get("json") if isinstance(target.get("json"), dict) else None,
                )
            steps.append(
                {
                    "name": target["name"],
                    "ok": True,
                    "url": target["url"],
                    "result": result,
                }
            )
        except Exception as exc:
            steps.append(
                {
                    "name": target["name"],
                    "ok": False,
                    "url": target["url"],
                    "error": str(exc),
                }
            )

    payload = {
        "check_order": list(LOCAL_NATIVE_CHECK_SEQUENCE),
        "steps": steps,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if all(bool(step["ok"]) for step in steps) else 1


def cmd_down(env_file: Path) -> int:
    source_env = load_env_file(env_file) if env_file.exists() else {}
    env = build_local_native_env(source_env)
    runtime_root = ensure_runtime_dirs(env)
    stopped = [stop_recorded_process(runtime_root, service_name) for service_name in reversed(PID_MANAGED_SERVICES)]
    print(
        json.dumps(
            {
                "runtime_root": str(runtime_root),
                "stopped": stopped,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Windows local native stack runner")
    subparsers = parser.add_subparsers(dest="command", required=True)

    for command in ("prepare", "up", "down", "status", "check"):
        sub = subparsers.add_parser(command)
        sub.add_argument(
            "--env-file",
            type=Path,
            default=BACKEND_DIR / ".env.local-native",
        )

    args = parser.parse_args()
    if args.command == "prepare":
        return cmd_prepare(args.env_file)
    if args.command == "up":
        return cmd_up(args.env_file)
    if args.command == "down":
        return cmd_down(args.env_file)
    if args.command == "status":
        return cmd_status(args.env_file)
    if args.command == "check":
        return cmd_check(args.env_file)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
