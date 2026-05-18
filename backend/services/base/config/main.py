"""Configuration center service with file-backed persistence."""

from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from services.base.config.store import ConfigStore

router = APIRouter(prefix="/config", tags=["Configuration Center"])

store = ConfigStore(Path(__file__).resolve().parents[3] / "local_storage" / "config_center" / "configs.json")


class ConfigItem(BaseModel):
    key: str
    value: Any
    env: str = "development"
    group: Optional[str] = None
    description: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = {}


class ConfigUpdate(BaseModel):
    value: Any
    description: Optional[str] = None


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_config(config: ConfigItem):
    record = store.set(
        key=config.key,
        value=config.value,
        env=config.env,
        group=config.group,
        description=config.description,
        metadata=config.metadata,
    )
    return {"code": 201, "message": "配置创建成功", "data": record}


@router.get("/{env}/{key}")
async def get_config(env: str, key: str, group: Optional[str] = None):
    config = store.get(env, key, group)
    if config is None:
        raise HTTPException(status_code=404, detail="配置不存在")
    return {"code": 200, "message": "success", "data": config}


@router.put("/{env}/{key}")
async def update_config(env: str, key: str, update: ConfigUpdate, group: Optional[str] = None):
    updated = store.update(env, key, update.value, group, update.description)
    if updated is None:
        raise HTTPException(status_code=404, detail="配置不存在")
    return {"code": 200, "message": "配置更新成功", "data": updated}


@router.delete("/{env}/{key}")
async def delete_config(env: str, key: str, group: Optional[str] = None):
    if store.delete(env, key, group):
        return {"code": 200, "message": "配置删除成功"}
    raise HTTPException(status_code=404, detail="配置不存在")


@router.get("/")
async def list_configs(env: Optional[str] = None, group: Optional[str] = None):
    items = store.list(env=env, group=group)
    return {"code": 200, "message": "success", "data": {"items": items, "total": len(items)}}


@router.get("/groups")
async def list_groups():
    groups = sorted({config["group"] for config in store.list() if config.get("group")})
    return {"code": 200, "message": "success", "data": {"items": groups, "total": len(groups)}}


@router.get("/{env}/{key}/history")
async def config_history(env: str, key: str, group: Optional[str] = None):
    config = store.get(env, key, group)
    if config is None:
        raise HTTPException(status_code=404, detail="配置不存在")

    return {
        "code": 200,
        "message": "success",
        "data": {
            "items": [
                {
                    "version": config["version"],
                    "value": config["value"],
                    "updated_at": config["updated_at"],
                }
            ]
        },
    }
