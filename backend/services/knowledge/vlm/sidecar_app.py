from __future__ import annotations

import base64
import json
import os
from typing import Any, Dict

import httpx
from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel


class HomeworkGradeRequest(BaseModel):
    mime_type: str
    prompt: str
    image_base64: str


def _stub_grade_payload() -> Dict[str, Any]:
    return {
        "score": 86,
        "total_score": 100,
        "summary": "Stub VLM completed layout grounding and returned review evidence.",
        "marks": [
            {
                "question_number": 1,
                "correct": False,
                "bbox": [0.22, 0.18, 0.44, 0.31],
                "confidence": 0.93,
                "reason": "Answer does not match the expected concept.",
            }
        ],
        "issues": [
            {
                "question_number": 1,
                "question_id": "q-1",
                "type": "concept_error",
                "severity": "error",
                "confidence": 0.93,
                "page": 0,
                "bbox": [0.22, 0.18, 0.44, 0.31],
                "anchor_snippet": "Student answer region",
                "description": "The answer region contains a concept misunderstanding.",
                "suggestion": "Revise the core concept before resubmitting.",
            }
        ],
    }


def _extract_json_payload(raw_content: Any) -> Dict[str, Any]:
    if isinstance(raw_content, dict):
        return raw_content
    if isinstance(raw_content, list):
        raw_content = "".join(str(item.get("text", "")) for item in raw_content if isinstance(item, dict))
    text = str(raw_content or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3:
            text = "\n".join(lines[1:-1])
    return json.loads(text or "{}")


def _normalize_ollama_marks(value: Any) -> list[dict]:
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    if isinstance(value, dict):
        normalized = []
        for key, score in value.items():
            try:
                question_number = int(str(key).strip())
            except ValueError:
                continue
            normalized.append(
                {
                    "question_number": question_number,
                    "correct": float(score or 0) > 0,
                    "bbox": [0.15, 0.12 + question_number * 0.08, 0.35, 0.12 + question_number * 0.08 + 0.05],
                    "reason": "Structured score extracted from Ollama response.",
                }
            )
        return normalized
    return []


def _normalize_ollama_issues(value: Any, marks: list[dict]) -> list[dict]:
    if isinstance(value, list):
        if all(isinstance(item, dict) for item in value):
            return value
        if all(isinstance(item, str) for item in value):
            normalized = []
            for index, description in enumerate(value, start=1):
                normalized.append(
                    {
                        "question_number": index,
                        "type": "review_note",
                        "severity": "info",
                        "description": description,
                        "suggestion": "Review the answer and compare it with the expected method.",
                    }
                )
            return normalized
    if marks:
        return [
            {
                "question_number": item.get("question_number"),
                "type": "review_note",
                "severity": "info" if item.get("correct") else "warning",
                "description": item.get("reason") or "Review this answer region.",
                "suggestion": "Check the localized answer region and revise if needed.",
            }
            for item in marks
        ]
    return []


async def _call_openai_compatible_backend(
    *,
    base_url: str,
    api_key: str | None,
    model_name: str,
    payload: HomeworkGradeRequest,
) -> Dict[str, Any]:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    request_body = {
        "model": model_name,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": payload.prompt},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{payload.mime_type};base64,{payload.image_base64}",
                        },
                    },
                ],
            }
        ],
        "temperature": 0.1,
    }

    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(f"{base_url.rstrip('/')}/chat/completions", headers=headers, json=request_body)
        response.raise_for_status()
        data = response.json()
    content = data.get("choices", [{}])[0].get("message", {}).get("content", "{}")
    parsed = _extract_json_payload(content)
    return {
        "score": parsed.get("score", 100),
        "total_score": parsed.get("total_score", 100),
        "summary": parsed.get("summary", "OpenAI-compatible VLM completed grading."),
        "marks": parsed.get("marks", []),
        "issues": parsed.get("issues", []),
    }


async def _probe_openai_compatible_backend(base_url: str, api_key: str | None) -> bool:
    if not base_url:
        return False
    headers = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(f"{base_url.rstrip('/')}/models", headers=headers)
        response.raise_for_status()
    return True


async def _probe_ollama_native_backend(base_url: str, model_name: str) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(f"{base_url.rstrip('/')}/api/tags")
        response.raise_for_status()
        payload = response.json()
    models = payload.get("models", []) if isinstance(payload, dict) else []
    model_names = [item.get("name", "") for item in models if isinstance(item, dict)]
    return {
        "available": True,
        "model_present": any(name == model_name or name.startswith(f"{model_name}:") for name in model_names),
    }


async def _call_ollama_native_backend(
    *,
    base_url: str,
    model_name: str,
    payload: HomeworkGradeRequest,
) -> Dict[str, Any]:
    request_body = {
        "model": model_name,
        "stream": False,
        "format": "json",
        "messages": [
            {
                "role": "user",
                "content": payload.prompt,
                "images": [payload.image_base64],
            }
        ],
    }
    async with httpx.AsyncClient(timeout=900) as client:
        response = await client.post(f"{base_url.rstrip('/')}/api/chat", json=request_body)
        response.raise_for_status()
        data = response.json()
    parsed = _extract_json_payload(data.get("message", {}).get("content", "{}"))
    marks = _normalize_ollama_marks(parsed.get("marks", []))
    issues = _normalize_ollama_issues(parsed.get("issues", []), marks)
    return {
        "score": parsed.get("score", 100),
        "total_score": parsed.get("total_score", 100),
        "summary": parsed.get("summary", "Ollama native grading completed."),
        "marks": marks,
        "issues": issues,
    }


def create_vlm_sidecar_app(env: Dict[str, str] | None = None) -> FastAPI:
    config = dict(env or os.environ)
    engine = config.get("VLM_SIDECAR_ENGINE", "stub")
    model_name = config.get("VLM_SIDECAR_MODEL", "Qwen/Qwen2.5-VL-7B-Instruct-AWQ")
    device = config.get("VLM_SIDECAR_DEVICE", "cuda")
    upstream_base_url = config.get("VLM_UPSTREAM_BASE_URL", "").strip()
    upstream_api_key = config.get("VLM_UPSTREAM_API_KEY", "").strip()
    ollama_base_url = config.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434").strip()
    ollama_model = config.get("OLLAMA_MODEL", "qwen2.5vl").strip()

    app = FastAPI(title="Research VLM Sidecar", version="1.0.0")

    @app.get("/health")
    async def health(response: Response):
        upstream_ready = None
        if engine == "openai_compat":
            try:
                upstream_ready = await _probe_openai_compatible_backend(upstream_base_url, upstream_api_key or None)
            except Exception:
                upstream_ready = False
        elif engine == "ollama_native":
            try:
                probe = await _probe_ollama_native_backend(ollama_base_url, ollama_model)
                upstream_ready = bool(probe["available"] and probe["model_present"])
            except Exception:
                upstream_ready = False
        if upstream_ready is False:
            response.status_code = 503
        return {
            "code": 200,
            "message": "success",
            "data": {
                "engine": engine,
                "model_name": ollama_model if engine == "ollama_native" else model_name,
                "device": device,
                "upstream_base_url": ollama_base_url if engine == "ollama_native" else (upstream_base_url or None),
                "upstream_ready": upstream_ready,
            },
        }

    @app.post("/grade/homework")
    async def grade_homework(request: HomeworkGradeRequest):
        # Validate payload early so reverse-proxied issues fail clearly.
        base64.b64decode(request.image_base64.encode("ascii"))

        try:
            if engine == "openai_compat":
                if not upstream_base_url:
                    raise RuntimeError("VLM_UPSTREAM_BASE_URL is required for openai_compat mode")
                data = await _call_openai_compatible_backend(
                    base_url=upstream_base_url,
                    api_key=upstream_api_key or None,
                    model_name=model_name,
                    payload=request,
                )
            elif engine == "ollama_native":
                data = await _call_ollama_native_backend(
                    base_url=ollama_base_url,
                    model_name=ollama_model,
                    payload=request,
                )
            else:
                data = _stub_grade_payload()
        except Exception as exc:
            raise HTTPException(
                status_code=502,
                detail={
                    "engine": engine,
                    "error": str(exc),
                    "upstream_base_url": ollama_base_url if engine == "ollama_native" else upstream_base_url,
                },
            ) from exc

        return {"code": 200, "message": "success", "data": data}

    return app


app = create_vlm_sidecar_app()
