"""Deployment helpers without backend settings side effects."""

from __future__ import annotations

from typing import Dict, List


REQUIRED_DEPLOY_ENV_KEYS = [
    "POSTGRES_PASSWORD",
    "NEO4J_PASSWORD",
    "MINIO_ROOT_USER",
    "MINIO_ROOT_PASSWORD",
    "KIMI_API_KEY",
    "SECRET_KEY",
    "PUBLIC_WEB_DOMAIN",
]


def build_public_endpoints(env: Dict[str, str]) -> Dict[str, str]:
    domain = (env.get("PUBLIC_WEB_DOMAIN") or "").strip()
    scheme = env.get("PUBLIC_WEB_SCHEME", "https").strip() or "https"
    base_url = (env.get("APP_BASE_URL") or f"{scheme}://{domain}").rstrip("/")
    api_public_base_url = (env.get("API_PUBLIC_BASE_URL") or f"{base_url}/api").rstrip("/")

    return {
        "PUBLIC_WEB_DOMAIN": domain,
        "APP_BASE_URL": base_url,
        "API_PUBLIC_BASE_URL": api_public_base_url,
        "RESEARCH_VLM_ENDPOINT": (env.get("RESEARCH_VLM_ENDPOINT") or "http://vlm-sidecar:8010").rstrip("/"),
        "MINIO_INTERNAL_ENDPOINT": env.get("MINIO_INTERNAL_ENDPOINT", "http://minio:9000").rstrip("/"),
        "ELASTICSEARCH_INTERNAL_URL": env.get("ELASTICSEARCH_INTERNAL_URL", "http://elasticsearch:9200").rstrip("/"),
    }


def validate_deploy_env(env: Dict[str, str]) -> List[str]:
    missing: List[str] = []
    for key in REQUIRED_DEPLOY_ENV_KEYS:
        if not (env.get(key) or "").strip():
            missing.append(key)
    return missing
