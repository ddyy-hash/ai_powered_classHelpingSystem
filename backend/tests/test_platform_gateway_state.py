from services.adapt.gateway.state import configure_platform_state, get_platform_snapshot


def test_configure_platform_state_marks_platform_connected():
    configure_platform_state("chaoxing", {"enabled": True, "api_key": "demo"})

    snapshot = get_platform_snapshot("chaoxing")

    assert snapshot["platform"] == "chaoxing"
    assert snapshot["connected"] is True
