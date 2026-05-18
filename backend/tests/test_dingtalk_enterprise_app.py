from services.adapt.gateway.dingtalk_app import build_dingtalk_auth_url


def test_build_dingtalk_auth_url_includes_redirect_and_app_key():
    url = build_dingtalk_auth_url(
        app_key="ding-app-key",
        redirect_uri="https://example.com/callback",
        state="demo-state",
    )

    assert "ding-app-key" in url
    assert "redirect_uri=" in url
    assert "state=demo-state" in url
