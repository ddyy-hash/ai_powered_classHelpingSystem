"""Qwen API client for LLM interactions."""

import json
import asyncio
import base64
from typing import Optional, List, Dict, Any, Union, AsyncGenerator
from common.core.config import settings
import httpx
from services.base.model_credentials.runtime import resolve_provider_runtime_settings


class QwenClient:
    """Qwen API client with multimodal support."""
    
    VISION_MODELS = {"qwen-vl", "qwen-vl-plus", "qwen-vl-max", "qwen2-vl", "qwen2-vl-plus", "qwen2-vl-max"}
    TEXT_MODELS = {"qwen-turbo", "qwen-plus", "qwen-max", "qwen-max-longcontext", "qwen2-turbo", "qwen2-plus", "qwen2-max"}
    SUPPORTED_MODELS = VISION_MODELS | TEXT_MODELS

    def __init__(self, api_key: str = None, endpoint: str = None, model: str = None):
        resolved = resolve_provider_runtime_settings("qwen", explicit_api_key=api_key, explicit_base_url=endpoint, explicit_model=model)
        self.api_key = resolved["api_key"]
        self.endpoint = resolved["base_url"] or settings.QWEN_API_BASE_URL
        self.model = resolved["default_model"] or settings.QWEN_MODEL
        base_timeout = float(settings.KIMI_TIMEOUT or 180) if hasattr(settings, 'KIMI_TIMEOUT') else 180
        self.timeout = httpx.Timeout(base_timeout, connect=15.0)
        self.max_retries = 5
        self.retry_delay = 3.0

    @staticmethod
    def extract_message_text(payload: Dict[str, Any]) -> str:
        if not isinstance(payload, dict): return ""
        message = (payload.get("choices") or [{}])[0].get("message", {})
        if not isinstance(message, dict): return ""
        content = message.get("content")
        if isinstance(content, str) and content.strip(): return content
        return ""

    def is_vision_model(self, model: str = None) -> bool:
        return (model or self.model) in self.VISION_MODELS

    def build_chat_payload(self, *, messages: List[Dict[str, Any]], temperature: float = 0.7, max_tokens: int = 2048, top_p: float = 0.9, model: Optional[str] = None, **kwargs) -> Dict[str, Any]:
        model = model or self.model
        payload = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
        if top_p and top_p != 0.9: payload["top_p"] = top_p
        return payload

    async def chat(self, messages: List[Dict[str, Any]], temperature: float = 0.7, max_tokens: int = 2048, top_p: float = 0.9, model: Optional[str] = None, **kwargs) -> Dict[str, Any]:
        if not self.api_key: return {"error": "Qwen API key not configured", "choices": [{"message": {"content": "API key not configured"}}]}
        url = f"{self.endpoint}/chat/completions"
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"}
        payload = self.build_chat_payload(messages=messages, temperature=temperature, max_tokens=max_tokens, top_p=top_p, model=model, **kwargs)
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"Qwen API request: model={payload['model']}, messages_count={len(messages)}")
        last_error = None
        retry_delay = self.retry_delay
        for attempt in range(self.max_retries):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(url, json=payload, headers=headers)
                    if response.status_code == 200: return response.json()
                    elif response.status_code == 429:
                        last_error = "API rate limit exceeded (429)"
                        if attempt < self.max_retries - 1:
                            logger.warning(f"Qwen API 429 rate limit, attempt {attempt+1}/{self.max_retries}, waiting {retry_delay:.1f}s")
                            await asyncio.sleep(retry_delay)
                            retry_delay = min(retry_delay * 2, 60.0)
                            continue
                        return {"error": f"API error: {response.status_code}", "detail": response.text}
                    else: return {"error": f"API error: {response.status_code}", "detail": response.text}
            except httpx.RequestError as e:
                last_error = f"Connection error: {str(e)}"
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(retry_delay)
                    retry_delay = min(retry_delay * 2, 60.0)
                    continue
            except asyncio.TimeoutError:
                last_error = f"Request timeout"
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(retry_delay)
                    retry_delay = min(retry_delay * 2, 60.0)
                    continue
            except Exception as e:
                last_error = f"Unexpected error: {str(e)}"
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(retry_delay)
                    retry_delay = min(retry_delay * 2, 60.0)
                    continue
        return {"error": last_error or "Unknown error"}

    async def chat_stream(self, messages: List[Dict[str, Any]], temperature: float = 0.7, max_tokens: int = 2048, top_p: float = 0.9, model: Optional[str] = None, **kwargs) -> AsyncGenerator[str, None]:
        if not self.api_key:
            yield f"data: {json.dumps({'error': 'API key not configured'})}\n\n"
            yield "data: [DONE]\n\n"
            return
        url = f"{self.endpoint}/chat/completions"
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"}
        model = model or self.model
        payload = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens, "stream": True}
        if top_p and top_p != 0.9: payload["top_p"] = top_p
        chunk_count = 0
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(self.timeout.read + 60)) as client:
                async with client.stream("POST", url, json=payload, headers=headers) as resp:
                    if resp.status_code == 200:
                        async for line in resp.aiter_lines():
                            if line.startswith("data: "):
                                chunk_count += 1
                                yield line + "\n"
                                if line == "data: [DONE]": break
                            elif line == "data: [DONE]":
                                yield "data: [DONE]\n\n"
                                break
                    elif resp.status_code == 429:
                        yield f"data: {json.dumps({'error': 'API rate limit exceeded'})}\n\n"
                    else:
                        yield f"data: {json.dumps({'error': f'API error: {resp.status_code}'})}\n\n"
        except httpx.TimeoutException:
            yield f"data: {json.dumps({'error': 'Request timeout'})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    def _detect_image_mime_from_base64(self, b64_data: str) -> str:
        if not b64_data: return "image/jpeg"
        try:
            import base64 as _b64_mod
            sample = b64_data[:30]
            raw = _b64_mod.b64decode(sample)
            if raw[:3] == b'\xff\xd8\xff': return "image/jpeg"
            if raw[:4] == b'\x89PNG': return "image/png"
            if raw[:3] == b'GIF': return "image/gif"
            if raw[:4] == b'RIFF' and raw[8:12] == b'WEBP': return "image/webp"
        except: pass
        return "image/jpeg"

    def build_image_url_block(self, image_data: str, mime_type: str = "image/jpeg") -> Dict[str, Any]:
        if image_data.startswith("data:") or image_data.startswith("http"): return {"type": "image_url", "image_url": {"url": image_data}}
        return {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{image_data}"}}

    def build_text_block(self, text: str) -> Dict[str, Any]:
        return {"type": "text", "text": text}

    async def vision_chat(self, prompt: str, images: List[Union[str, bytes]] = None, system_prompt: str = "你是通义千问，由阿里云提供的智能AI助手。", **kwargs) -> str:
        content_blocks = []
        if images:
            for img in images:
                if isinstance(img, bytes):
                    b64 = base64.b64encode(img).decode()
                    mime_type = self._detect_image_mime_from_base64(b64)
                    content_blocks.append(self.build_image_url_block(b64, mime_type))
                else:
                    if img.startswith("data:") or img.startswith("http"): content_blocks.append(self.build_image_url_block(img))
                    else: content_blocks.append(self.build_image_url_block(img, self._detect_image_mime_from_base64(img)))
        content_blocks.append(self.build_text_block(prompt))
        messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": content_blocks}]
        result = await self.chat(messages, **kwargs)
        if "choices" in result and len(result["choices"]) > 0: return result["choices"][0]["message"]["content"]
        return result.get("error", "Unknown error")

    async def chat_completion(self, prompt: str, system_prompt: str = "You are a helpful teaching assistant.", **kwargs) -> str:
        messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}]
        result = await self.chat(messages, **kwargs)
        if "error" in result: return f"Error: {result['error']}"
        if "choices" in result and len(result["choices"]) > 0: return result["choices"][0]["message"]["content"]
        return result.get("error", "Unknown error")

    async def chat_stream_simple(self, prompt: str, system_prompt: str = "You are a helpful teaching assistant.", **kwargs) -> AsyncGenerator[str, None]:
        messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}]
        async for chunk in self.chat_stream(messages, **kwargs): yield chunk


qwen_client = QwenClient()

async def get_qwen_response(prompt: str, system_prompt: str = "You are a helpful teaching assistant.", **kwargs) -> str:
    return await qwen_client.chat_completion(prompt, system_prompt, **kwargs)

async def get_qwen_stream(prompt: str, system_prompt: str = "You are a helpful teaching assistant.", **kwargs) -> AsyncGenerator[str, None]:
    async for chunk in qwen_client.chat_stream_simple(prompt, system_prompt, **kwargs): yield chunk