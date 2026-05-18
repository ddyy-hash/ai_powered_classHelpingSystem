from __future__ import annotations

import os
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]


def _resolve_repo_path(path_value: str | None, default_relative: str) -> Path:
    raw = (path_value or default_relative).strip()
    path = Path(raw)
    return path if path.is_absolute() else REPO_ROOT / path


def prepare_model_hub_env(
    *,
    endpoint: str | None = None,
    cache_dir: str | None = None,
) -> dict[str, str]:
    from common.core.config import settings

    resolved_endpoint = (endpoint or settings.HUGGINGFACE_ENDPOINT or "").strip()
    hf_home = _resolve_repo_path(cache_dir or settings.HUGGINGFACE_CACHE_DIR, "runtime/native/hf-cache")
    hub_cache = hf_home / "hub"
    transformers_cache = hf_home / "transformers"
    sentence_transformers_cache = hf_home / "sentence-transformers"

    for directory in (hf_home, hub_cache, transformers_cache, sentence_transformers_cache):
        directory.mkdir(parents=True, exist_ok=True)

    updates = {
        "HF_HOME": str(hf_home),
        "HF_HUB_CACHE": str(hub_cache),
        "TRANSFORMERS_CACHE": str(transformers_cache),
        "SENTENCE_TRANSFORMERS_HOME": str(sentence_transformers_cache),
        "HF_HUB_DISABLE_TELEMETRY": "1",
        "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
    }
    if resolved_endpoint:
        updates["HF_ENDPOINT"] = resolved_endpoint

    os.environ.update(updates)
    return updates
