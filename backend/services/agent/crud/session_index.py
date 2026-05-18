import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


def _session_file(sessions_dir: Path, session_id: str) -> Path:
    return sessions_dir / f"{session_id}.json"


def _meta_file(sessions_dir: Path, session_id: str) -> Path:
    return sessions_dir / f"{session_id}.meta.json"


def _derive_title(messages: List[dict]) -> str:
    first_user = next(
        (msg for msg in messages if msg.get("role") == "user" and msg.get("content")),
        None,
    )
    return str((first_user or {}).get("content") or "Untitled Session")[:24]


def load_session_bundle(sessions_dir: Path, session_id: str) -> Optional[Dict[str, Any]]:
    session_path = _session_file(sessions_dir, session_id)
    if not session_path.exists():
        return None

    try:
        messages = json.loads(session_path.read_text(encoding="utf-8"))
    except Exception:
        messages = []

    metadata = {}
    meta_path = _meta_file(sessions_dir, session_id)
    if meta_path.exists():
        try:
            metadata = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            metadata = {}

    return {
        "session_id": session_id,
        "messages": messages,
        "metadata": metadata,
    }


def save_session_bundle(
    sessions_dir: Path,
    session_id: str,
    messages: List[dict],
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    sessions_dir.mkdir(parents=True, exist_ok=True)

    previous_bundle = load_session_bundle(sessions_dir, session_id) or {"metadata": {}}

    _session_file(sessions_dir, session_id).write_text(
        json.dumps(messages, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    merged = {
        **previous_bundle.get("metadata", {}),
        **(metadata or {}),
        "session_id": session_id,
        "title": (metadata or {}).get("title")
        or previous_bundle.get("metadata", {}).get("title")
        or _derive_title(messages),
        "message_count": len(messages),
        "updated_at": datetime.utcnow().isoformat(),
    }
    if "created_at" not in merged:
        merged["created_at"] = merged["updated_at"]

    _meta_file(sessions_dir, session_id).write_text(
        json.dumps(merged, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return merged


def list_session_summaries(
    sessions_dir: Path,
    student_id: Optional[str] = None,
    agent_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    sessions_dir.mkdir(parents=True, exist_ok=True)
    summaries: List[Dict[str, Any]] = []

    for meta_path in sessions_dir.glob("*.meta.json"):
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            continue

        if student_id and meta.get("student_id") != student_id:
            continue
        if agent_id and meta.get("agent_id") != agent_id:
            continue

        summaries.append(meta)

    summaries.sort(key=lambda item: item.get("updated_at", ""), reverse=True)
    return summaries


def delete_session_bundle(sessions_dir: Path, session_id: str) -> bool:
    deleted = False
    for path in (_session_file(sessions_dir, session_id), _meta_file(sessions_dir, session_id)):
        if path.exists():
            path.unlink()
            deleted = True
    return deleted
