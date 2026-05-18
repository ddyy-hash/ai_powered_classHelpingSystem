#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
import urllib.error
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from deploy_helpers import build_public_endpoints, validate_deploy_env


def load_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def compose_cmd(env_file: Path, *, include_extend: bool = False, profiles: list[str] | None = None) -> list[str]:
    cmd = [
        "docker",
        "compose",
        "--env-file",
        str(env_file),
        "-f",
        str(ROOT_DIR / "deploy" / "compose.core.yml"),
    ]
    if include_extend:
        cmd += ["-f", str(ROOT_DIR / "deploy" / "compose.extend.yml")]
    for profile in profiles or []:
        cmd += ["--profile", profile]
    return cmd


def run_checked(command: list[str]) -> None:
    subprocess.run(command, check=True, cwd=ROOT_DIR)


def require_command(name: str) -> None:
    if shutil.which(name) is None:
        raise SystemExit(f"Missing required command: {name}")


def require_docker_daemon() -> None:
    result = subprocess.run(
        ["docker", "info"],
        cwd=ROOT_DIR,
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        return
    stderr = (result.stderr or "").strip()
    stdout = (result.stdout or "").strip()
    detail = stderr or stdout or "docker daemon unavailable"
    raise SystemExit(
        "Docker daemon is not ready. Start Docker Desktop with admin privileges and ensure the Linux engine is running.\n"
        f"Detail: {detail}"
    )


def cmd_prepare(env_file: Path) -> int:
    if not env_file.exists():
        raise SystemExit(f"Env file not found: {env_file}")

    env = load_env_file(env_file)
    missing = validate_deploy_env(env)
    if missing:
        raise SystemExit(f"Missing required deploy env keys: {', '.join(missing)}")

    require_command("docker")
    run_checked(["docker", "compose", "version"])
    require_docker_daemon()

    sidecar_engine = env.get("VLM_SIDECAR_ENGINE", "stub")
    if sidecar_engine != "stub" and shutil.which("nvidia-smi") is None:
        raise SystemExit("nvidia-smi not found but GPU VLM mode is enabled")

    config_command = compose_cmd(env_file, include_extend=True, profiles=["vlm-engine"]) + ["config"]
    run_checked(config_command)

    resolved = build_public_endpoints(env)
    print("Deployment environment validated.")
    print(resolved)
    return 0


def cmd_up(env_file: Path, include_extend: bool, profiles: list[str]) -> int:
    command = compose_cmd(env_file, include_extend=include_extend, profiles=profiles) + ["up", "-d", "--build"]
    run_checked(command)
    return 0


def _check_public_url(url: str) -> None:
    with urllib.request.urlopen(url, timeout=20) as response:
        if response.status >= 400:
            raise RuntimeError(f"Unexpected status for {url}: {response.status}")


def _check_stream(api_base_url: str) -> None:
    stream_url = f"{api_base_url}/v1/chat/message/stream"
    payload = {
        "message": "请简单解释多态",
        "student_id": "deploy-check",
        "session_id": "deploy-check",
        "mode": "general",
        "thinking": False,
    }
    request = urllib.request.Request(
        stream_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        content_type = response.headers.get("Content-Type", "")
        if "text/event-stream" not in content_type:
            raise RuntimeError(f"Unexpected stream content-type: {content_type}")
        chunk = response.read(512).decode("utf-8", errors="replace")
        if chunk.strip():
            return
    raise RuntimeError("SSE endpoint returned no streamed payload")


def _check_sidecar(env_file: Path) -> None:
    command = compose_cmd(env_file) + [
        "exec",
        "-T",
        "vlm-sidecar",
        "python",
        "-c",
        "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8010/health', timeout=10).status)",
    ]
    run_checked(command)


def cmd_check(env_file: Path) -> int:
    env = load_env_file(env_file)
    endpoints = build_public_endpoints(env)
    app_base_url = endpoints["APP_BASE_URL"]
    api_base_url = endpoints["API_PUBLIC_BASE_URL"]

    _check_public_url(app_base_url)
    _check_public_url(f"{api_base_url}/v1/knowledge/research/registry")
    _check_public_url(f"{api_base_url}/v1/knowledge/research/runtime?query=请总结这一章的重点")
    _check_stream(api_base_url)
    _check_sidecar(env_file)

    print("Deployment health checks passed.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Deployment stack helper")
    subparsers = parser.add_subparsers(dest="command", required=True)

    prepare_parser = subparsers.add_parser("prepare")
    prepare_parser.add_argument("--env-file", required=True, type=Path)

    up_parser = subparsers.add_parser("up")
    up_parser.add_argument("--env-file", required=True, type=Path)
    up_parser.add_argument("--include-extend", action="store_true")
    up_parser.add_argument("--profile", action="append", default=[])

    check_parser = subparsers.add_parser("check")
    check_parser.add_argument("--env-file", required=True, type=Path)

    args = parser.parse_args()
    if args.command == "prepare":
        return cmd_prepare(args.env_file)
    if args.command == "up":
        return cmd_up(args.env_file, args.include_extend, args.profile)
    if args.command == "check":
        return cmd_check(args.env_file)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
