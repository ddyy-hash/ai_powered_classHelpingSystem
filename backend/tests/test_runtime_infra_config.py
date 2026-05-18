from pathlib import Path

from common.core.config import Settings
from common.core.model_hub import prepare_model_hub_env
from services.knowledge.prompt.main import get_prompt_schema_sql


def test_elasticsearch_url_defaults_to_http_for_local_native():
    settings = Settings(_env_file=None, ELASTICSEARCH_HOST="127.0.0.1", ELASTICSEARCH_PORT=9200)

    assert settings.get_elasticsearch_url() == "http://127.0.0.1:9200"


def test_elasticsearch_url_respects_explicit_scheme_override():
    settings = Settings(
        _env_file=None,
        ELASTICSEARCH_HOST="127.0.0.1",
        ELASTICSEARCH_PORT=9200,
        ELASTICSEARCH_SCHEME="https",
    )

    assert settings.get_elasticsearch_url() == "https://127.0.0.1:9200"


def test_prepare_model_hub_env_sets_repo_local_cache_dirs(monkeypatch):
    monkeypatch.setenv("HF_ENDPOINT", "")
    monkeypatch.setenv("HF_HOME", "")
    cache_dir = Path.cwd() / ".tmp" / "test-runtime-infra-config" / "hf-cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    updates = prepare_model_hub_env(endpoint="https://hf-mirror.com", cache_dir=str(cache_dir))

    assert updates["HF_ENDPOINT"] == "https://hf-mirror.com"
    assert updates["HF_HOME"].endswith("hf-cache")
    assert updates["HF_HUB_CACHE"].endswith("hf-cache\\hub")
    assert updates["SENTENCE_TRANSFORMERS_HOME"].endswith("hf-cache\\sentence-transformers")


def test_prompt_schema_sql_includes_required_tables():
    ddl = "\n".join(get_prompt_schema_sql())

    assert "prompt_templates" in ddl
    assert "prompt_versions" in ddl
    assert "prompt_experiments" in ddl
