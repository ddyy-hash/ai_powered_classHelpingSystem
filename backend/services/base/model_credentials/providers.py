from __future__ import annotations

from common.core.config import settings


PROVIDER_REGISTRY = {
    "kimi": {
        "label": "Kimi",
        "default_base_url": lambda: settings.KIMI_API_ENDPOINT,
        "default_model": lambda: settings.KIMI_MODEL,
        "default_api_key": lambda: settings.KIMI_API_KEY,
    },
    "openai": {
        "label": "OpenAI",
        "default_base_url": lambda: settings.OPENAI_API_BASE_URL,
        "default_model": lambda: settings.OPENAI_MODEL,
        "default_api_key": lambda: settings.OPENAI_API_KEY,
    },
    "anthropic": {
        "label": "Anthropic",
        "default_base_url": lambda: settings.ANTHROPIC_API_BASE_URL,
        "default_model": lambda: settings.ANTHROPIC_MODEL,
        "default_api_key": lambda: settings.ANTHROPIC_API_KEY,
    },
    "qwen": {
        "label": "Qwen",
        "default_base_url": lambda: settings.QWEN_API_BASE_URL,
        "default_model": lambda: settings.QWEN_MODEL,
        "default_api_key": lambda: settings.QWEN_API_KEY,
    },
    "deepseek": {
        "label": "DeepSeek",
        "default_base_url": lambda: settings.DEEPSEEK_API_BASE_URL,
        "default_model": lambda: settings.DEEPSEEK_MODEL,
        "default_api_key": lambda: settings.DEEPSEEK_API_KEY,
    },
}


def get_supported_providers() -> list[str]:
    return list(PROVIDER_REGISTRY.keys())


def is_supported_provider(provider: str) -> bool:
    return provider in PROVIDER_REGISTRY


def get_provider_defaults(provider: str) -> dict[str, str | None]:
    config = PROVIDER_REGISTRY[provider]
    return {
        "provider": provider,
        "label": config["label"],
        "base_url": config["default_base_url"](),
        "default_model": config["default_model"](),
        "api_key": config["default_api_key"](),
    }
