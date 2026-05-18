from __future__ import annotations

import json
from datetime import datetime, UTC
from pathlib import Path


def append_delivery_log(log_file: Path, payload: dict) -> None:
    items = []
    if log_file.exists():
        items = json.loads(log_file.read_text(encoding="utf-8"))
    items.append(
        {
            **payload,
            "created_at": datetime.now(UTC).isoformat(),
        }
    )
    log_file.parent.mkdir(parents=True, exist_ok=True)
    log_file.write_text(json.dumps(items[-100:], ensure_ascii=False, indent=2), encoding="utf-8")


def list_delivery_logs(log_file: Path) -> list[dict]:
    if not log_file.exists():
        return []
    items = json.loads(log_file.read_text(encoding="utf-8"))
    return list(reversed(items))
