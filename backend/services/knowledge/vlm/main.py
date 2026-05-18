from __future__ import annotations

import base64
from typing import Any, Dict, Optional

import httpx
from fastapi import APIRouter, Query

from common.core.config import settings
from services.knowledge.runtime_registry import build_runtime_registry, utcnow_iso

router = APIRouter(prefix="/knowledge/vlm", tags=["Local VLM Runtime"])

_vlm_state: Dict[str, Any] = {
    "recommended_model": getattr(settings, "RESEARCH_VLM_MODEL", "Qwen/Qwen2.5-VL-7B-Instruct-AWQ"),
    "requested_device": getattr(settings, "RESEARCH_VLM_DEVICE_HINT", "cuda"),
    "actual_model": None,
    "actual_device": "offline",
    "initialized": False,
    "loaded_models": [],
    "fallback_reason": "sidecar_unavailable",
    "last_preload_at": None,
    "last_error": None,
    "engine": "sidecar",
    "sidecar_endpoint": getattr(settings, "RESEARCH_VLM_ENDPOINT", "").rstrip("/"),
}


def _probe_vlm_sidecar(endpoint: str, timeout: int) -> Dict[str, Any]:
    if not endpoint:
        return {"available": False, "error": "sidecar_not_configured"}

    last_error = "sidecar_unreachable"
    for url in (f"{endpoint}/health", f"{endpoint}/status"):
        try:
            response = httpx.get(url, timeout=timeout)
            if response.status_code >= 400:
                continue
            payload = response.json() if "application/json" in response.headers.get("content-type", "") else {}
            data = payload.get("data") if isinstance(payload, dict) and "data" in payload else payload
            if not isinstance(data, dict):
                data = {}
            return {
                "available": True,
                "engine": data.get("engine", "sidecar"),
                "device": data.get("device") or data.get("actual_device") or getattr(settings, "RESEARCH_VLM_DEVICE_HINT", "cuda"),
                "model_name": data.get("model_name") or data.get("actual_model") or _vlm_state["recommended_model"],
            }
        except Exception as exc:  # pragma: no cover
            last_error = str(exc)
    return {"available": False, "error": last_error}


def get_vlm_registry_status() -> Dict[str, Any]:
    if _vlm_state["sidecar_endpoint"]:
        try:
            probe = _probe_vlm_sidecar(
                _vlm_state["sidecar_endpoint"],
                min(int(getattr(settings, "RESEARCH_VLM_TIMEOUT", 12)), 10),
            )
            if probe.get("available"):
                _vlm_state["initialized"] = True
                _vlm_state["actual_model"] = probe.get("model_name", _vlm_state["recommended_model"])
                _vlm_state["actual_device"] = probe.get("device", _vlm_state["requested_device"])
                _vlm_state["loaded_models"] = [_vlm_state["actual_model"]]
                _vlm_state["last_error"] = None
                _vlm_state["fallback_reason"] = None
                _vlm_state["engine"] = probe.get("engine", "sidecar")
            elif _vlm_state["last_preload_at"] is not None:
                _vlm_state["initialized"] = False
                _vlm_state["actual_model"] = None
                _vlm_state["actual_device"] = "offline"
                _vlm_state["loaded_models"] = []
                _vlm_state["last_error"] = probe.get("error")
                _vlm_state["fallback_reason"] = "sidecar_unavailable"
                _vlm_state["engine"] = "sidecar"
        except Exception:
            pass
    return build_runtime_registry(
        recommended_model=_vlm_state["recommended_model"],
        actual_model=_vlm_state["actual_model"],
        requested_device=_vlm_state["requested_device"],
        actual_device=_vlm_state["actual_device"],
        initialized=_vlm_state["initialized"],
        loaded_models=_vlm_state["loaded_models"],
        fallback_reason=_vlm_state["fallback_reason"],
        last_preload_at=_vlm_state["last_preload_at"],
        last_error=_vlm_state["last_error"],
        engine=_vlm_state["engine"],
        capabilities=["layout_grounding", "evidence_extraction", "question_localization"],
        extras={"sidecar_endpoint": _vlm_state["sidecar_endpoint"]},
    )


def preload_vlm_runtime(
    *,
    model_name: Optional[str] = None,
    device: Optional[str] = None,
    endpoint: Optional[str] = None,
    timeout: Optional[int] = None,
) -> Dict[str, Any]:
    _vlm_state["recommended_model"] = model_name or _vlm_state["recommended_model"]
    _vlm_state["requested_device"] = device or _vlm_state["requested_device"]
    _vlm_state["sidecar_endpoint"] = (endpoint or _vlm_state["sidecar_endpoint"]).rstrip("/")
    _vlm_state["last_preload_at"] = utcnow_iso()

    probe = _probe_vlm_sidecar(
        _vlm_state["sidecar_endpoint"],
        timeout or getattr(settings, "RESEARCH_VLM_TIMEOUT", 12),
    )

    if probe.get("available"):
        _vlm_state["initialized"] = True
        _vlm_state["actual_model"] = probe.get("model_name", _vlm_state["recommended_model"])
        _vlm_state["actual_device"] = probe.get("device", _vlm_state["requested_device"])
        _vlm_state["loaded_models"] = [_vlm_state["actual_model"]]
        _vlm_state["last_error"] = None
        _vlm_state["fallback_reason"] = None
        _vlm_state["engine"] = probe.get("engine", "sidecar")
    else:
        _vlm_state["initialized"] = False
        _vlm_state["actual_model"] = None
        _vlm_state["actual_device"] = "offline"
        _vlm_state["loaded_models"] = []
        _vlm_state["last_error"] = probe.get("error")
        _vlm_state["fallback_reason"] = "sidecar_unavailable"
        _vlm_state["engine"] = "sidecar"

    return get_vlm_registry_status()


async def grade_homework_image_local(
    image_bytes: bytes,
    image_mime: str,
    *,
    prompt: str | None = None,
) -> Dict[str, Any]:
    status = get_vlm_registry_status()
    endpoint = status.get("sidecar_endpoint")
    if not endpoint:
        return {"available": False, "error": "sidecar_not_configured", "status": status}

    payload = {
        "mime_type": image_mime,
        "prompt": prompt or (
            "你是作业批改视觉模型。"
            "请严格只返回一个 JSON 对象，不要输出 Markdown。"
            "字段必须包含 score,total_score,summary,marks,issues。"
            "marks 必须是数组，每项至少包含 question_number,correct,bbox,reason。"
            "issues 必须是数组，每项至少包含 question_number,type,severity,description,suggestion。"
            "请基于图像定位主要答题区域并给出结构化批改证据。"
        ),
        "image_base64": base64.b64encode(image_bytes).decode("ascii"),
    }

    try:
        timeout = max(int(getattr(settings, "RESEARCH_VLM_TIMEOUT", 20)), 900)
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(f"{endpoint}/grade/homework", json=payload)
        response.raise_for_status()
        data = response.json()
        if isinstance(data, dict) and "data" in data and isinstance(data["data"], dict):
            data = data["data"]
        if not isinstance(data, dict):
            data = {}
        return {
            "available": True,
            "engine": status["engine"],
            "model_name": status["actual_model"] or status["recommended_model"],
            "marks": data.get("marks", []),
            "issues": data.get("issues", []),
            "summary": data.get("summary"),
            "score": data.get("score", 100),
            "total_score": data.get("total_score", 100),
            "raw_response": data,
        }
    except Exception as exc:  # pragma: no cover
        _vlm_state["last_error"] = str(exc)
        _vlm_state["fallback_reason"] = "sidecar_request_failed"
        return {"available": False, "error": str(exc), "status": get_vlm_registry_status()}


@router.get("/status")
async def get_status():
    return {"code": 200, "message": "success", "data": get_vlm_registry_status()}


@router.post("/preload")
async def preload(
    model_name: str | None = Query(None),
    device: str | None = Query(None),
    endpoint: str | None = Query(None),
):
    return {
        "code": 200,
        "message": "success",
        "data": preload_vlm_runtime(model_name=model_name, device=device, endpoint=endpoint),
    }
