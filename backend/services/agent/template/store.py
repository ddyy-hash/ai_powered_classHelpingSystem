import json
from datetime import datetime, UTC
from pathlib import Path
from uuid import uuid4


TEMPLATE_STORE_FILE = Path(__file__).resolve().parent / "data" / "templates.json"


def _ensure_parent():
    TEMPLATE_STORE_FILE.parent.mkdir(parents=True, exist_ok=True)


def load_templates():
    _ensure_parent()
    if not TEMPLATE_STORE_FILE.exists():
        return [
            {"id": "1", "name": "答疑Agent", "type": "chat", "config": {"llm": "kimi", "rag_enabled": True}},
            {"id": "2", "name": "批改Agent", "type": "grading", "config": {"auto_grade": True}},
        ]
    try:
        return json.loads(TEMPLATE_STORE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_templates(templates):
    _ensure_parent()
    TEMPLATE_STORE_FILE.write_text(json.dumps(templates, ensure_ascii=False, indent=2), encoding="utf-8")


def create_template_record(data):
    templates = load_templates()
    template = {"id": str(uuid4()), **data, "created_at": datetime.now(UTC).isoformat()}
    templates.append(template)
    save_templates(templates)
    return template
