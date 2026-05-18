from services.base.model_credentials.runtime import (
    clear_request_model_credentials_context,
    resolve_provider_runtime_settings,
    set_request_model_credentials_context,
)


def teardown_function():
    clear_request_model_credentials_context()


def test_resolve_provider_runtime_settings_prefers_request_bound_values():
    set_request_model_credentials_context(
        user_id="user-1",
        credentials={
            "kimi": {
                "api_key": "user-kimi-key",
                "base_url": "https://user-kimi.example/v1",
                "default_model": "kimi-k2.5",
            }
        },
    )

    resolved = resolve_provider_runtime_settings(
        "kimi",
        env_defaults={
            "api_key": "env-kimi-key",
            "base_url": "https://env-kimi.example/v1",
            "default_model": "kimi-env",
        },
    )

    assert resolved["api_key"] == "user-kimi-key"
    assert resolved["base_url"] == "https://user-kimi.example/v1"
    assert resolved["default_model"] == "kimi-k2.5"
    assert resolved["source"] == "user"


def test_resolve_provider_runtime_settings_prefers_explicit_over_user_and_env():
    set_request_model_credentials_context(
        user_id="user-1",
        credentials={
            "kimi": {
                "api_key": "user-kimi-key",
                "base_url": "https://user-kimi.example/v1",
                "default_model": "kimi-k2.5",
            }
        },
    )

    resolved = resolve_provider_runtime_settings(
        "kimi",
        explicit_api_key="explicit-key",
        explicit_base_url="https://explicit.example/v1",
        explicit_model="kimi-explicit",
        env_defaults={
            "api_key": "env-kimi-key",
            "base_url": "https://env-kimi.example/v1",
            "default_model": "kimi-env",
        },
    )

    assert resolved["api_key"] == "explicit-key"
    assert resolved["base_url"] == "https://explicit.example/v1"
    assert resolved["default_model"] == "kimi-explicit"
    assert resolved["source"] == "explicit"
