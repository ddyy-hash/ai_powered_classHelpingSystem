from services.adapt.gateway.mooc_scraper import (
    _build_login_attempts,
    _hash_cellphone_password,
    _image_bytes_to_data_url,
    _looks_like_phone_number,
)


def test_hash_cellphone_password_matches_frontend_rule():
    assert _hash_cellphone_password("19034679262", "Dingyu123") == "58cd253721d8b8d1c9b69799c4b5b52e"


def test_build_login_attempts_prefers_web_and_phone_fallback_for_phone_number():
    attempts = _build_login_attempts("19034679262", "Dingyu123")
    assert [item["name"] for item in attempts] == ["web_form", "cellphone_form"]


def test_build_login_attempts_uses_only_web_for_non_phone_account():
    attempts = _build_login_attempts("teacher@example.com", "mooc-secret")
    assert [item["name"] for item in attempts] == ["web_form"]


def test_looks_like_phone_number_only_accepts_mainland_mobile_format():
    assert _looks_like_phone_number("19034679262") is True
    assert _looks_like_phone_number("teacher@example.com") is False
    assert _looks_like_phone_number("123456") is False


def test_image_bytes_to_data_url_builds_png_data_uri():
    result = _image_bytes_to_data_url(b"\x89PNG\r\n\x1a\n", "image/png")
    assert result.startswith("data:image/png;base64,")
