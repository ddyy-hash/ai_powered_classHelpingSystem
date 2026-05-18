import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional


def compose_config_key(env: str, group: Optional[str], key: str) -> str:
    return f"{env}:{group or 'default'}:{key}"


class ConfigStore:
    def __init__(self, file_path: Path):
        self.file_path = Path(file_path)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self._data: Dict[str, dict] = {}
        self._load()

    def _load(self):
        if not self.file_path.exists():
            self._data = {}
            return
        try:
            self._data = json.loads(self.file_path.read_text(encoding="utf-8"))
        except Exception:
            self._data = {}

    def _persist(self):
        self.file_path.write_text(
            json.dumps(self._data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def set(self, key: str, value: Any, env: str, group: Optional[str] = None, description: Optional[str] = None, metadata: Optional[Dict[str, Any]] = None):
        config_key = compose_config_key(env, group, key)
        now = datetime.now().isoformat()
        current = self._data.get(config_key)
        record = {
            "id": current["id"] if current else str(uuid.uuid4()),
            "key": key,
            "value": value,
            "env": env,
            "group": group,
            "description": description or current.get("description", "") if current else (description or ""),
            "metadata": metadata or current.get("metadata", {}) if current else (metadata or {}),
            "version": (current.get("version", 0) + 1) if current else 1,
            "created_at": current.get("created_at", now) if current else now,
            "updated_at": now,
        }
        self._data[config_key] = record
        self._persist()
        return record

    def get(self, env: str, key: str, group: Optional[str] = None) -> Optional[dict]:
        return self._data.get(compose_config_key(env, group, key))

    def update(self, env: str, key: str, value: Any, group: Optional[str] = None, description: Optional[str] = None):
        current = self.get(env, key, group)
        if not current:
            return None
        return self.set(
            key=key,
            value=value,
            env=env,
            group=group,
            description=description if description is not None else current.get("description"),
            metadata=current.get("metadata", {}),
        )

    def delete(self, env: str, key: str, group: Optional[str] = None) -> bool:
        config_key = compose_config_key(env, group, key)
        if config_key not in self._data:
            return False
        del self._data[config_key]
        self._persist()
        return True

    def list(self, env: Optional[str] = None, group: Optional[str] = None):
        items = []
        for config in self._data.values():
            if (env is None or config["env"] == env) and (group is None or config["group"] == group):
                items.append(config)
        return items
