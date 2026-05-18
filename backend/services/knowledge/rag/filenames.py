from __future__ import annotations

import hashlib
import re
from pathlib import Path


_CORRUPTED_TEXT_PATTERN = re.compile(r"\?{2,}|\ufffd")
_HASH_SUFFIX_PATTERN = re.compile(r"-([a-f0-9]{6,})(?=\.[^.]+$|$)", re.IGNORECASE)


def filename_needs_repair(filename: str | None) -> bool:
    if not filename:
        return True
    return bool(_CORRUPTED_TEXT_PATTERN.search(filename))


def normalize_rag_filename(filename: str | None, fallback_key: str = "") -> str:
    candidate = (filename or "").strip()
    if candidate and not filename_needs_repair(candidate):
        return candidate

    suffix_match = _HASH_SUFFIX_PATTERN.search(candidate)
    suffix = suffix_match.group(1).lower() if suffix_match else ""

    if not suffix and fallback_key:
        suffix = hashlib.sha1(fallback_key.encode("utf-8", errors="ignore")).hexdigest()[:6]

    ext = Path(candidate).suffix if candidate else ""
    if suffix:
        return f"知识文档-{suffix}{ext}"
    if ext:
        return f"知识文档{ext}"
    return "知识文档"
