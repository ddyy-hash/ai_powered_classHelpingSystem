import json
from datetime import datetime, UTC
from pathlib import Path


DEPLOY_STATE_FILE = Path(__file__).resolve().parent / "data" / "deployments.json"


def _load_deployments():
    DEPLOY_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not DEPLOY_STATE_FILE.exists():
        return {}
    try:
        return json.loads(DEPLOY_STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_deployments(payload):
    DEPLOY_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    DEPLOY_STATE_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def deploy_agent_state(agent_id: str, config: dict | None = None):
    deployments = _load_deployments()
    deployments[agent_id] = {
        "agent_id": agent_id,
        "status": "running",
        "config": config or {},
        "replicas": 1,
        "updated_at": datetime.now(UTC).isoformat(),
        "pod": f"agent-{agent_id[:8]}",
    }
    _save_deployments(deployments)
    return deployments[agent_id]


def get_agent_status(agent_id: str):
    deployments = _load_deployments()
    return deployments.get(agent_id, {
        "agent_id": agent_id,
        "status": "stopped",
        "config": {},
        "replicas": 0,
        "updated_at": None,
        "pod": None,
    })
