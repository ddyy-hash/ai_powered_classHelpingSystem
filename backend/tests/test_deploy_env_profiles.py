from deploy_helpers import build_public_endpoints, validate_deploy_env


def test_build_public_endpoints_uses_domain_as_default_base_urls():
    endpoints = build_public_endpoints(
        {
            "PUBLIC_WEB_DOMAIN": "edu.example.com",
            "RESEARCH_VLM_ENDPOINT": "http://vlm-sidecar:8010",
        }
    )

    assert endpoints["APP_BASE_URL"] == "https://edu.example.com"
    assert endpoints["API_PUBLIC_BASE_URL"] == "https://edu.example.com/api"
    assert endpoints["PUBLIC_WEB_DOMAIN"] == "edu.example.com"


def test_validate_deploy_env_reports_missing_required_fields():
    errors = validate_deploy_env(
        {
            "POSTGRES_PASSWORD": "",
            "KIMI_API_KEY": "",
            "PUBLIC_WEB_DOMAIN": "",
        }
    )

    assert "POSTGRES_PASSWORD" in errors
    assert "KIMI_API_KEY" in errors
    assert "PUBLIC_WEB_DOMAIN" in errors
