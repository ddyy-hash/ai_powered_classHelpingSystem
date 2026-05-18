from pathlib import Path

from services.base.config.store import (
    ConfigStore,
    compose_config_key,
)


def test_compose_config_key():
    assert compose_config_key("development", "frontend_settings", "settings_notifications") == "development:frontend_settings:settings_notifications"
    assert compose_config_key("production", None, "feature_x") == "production:default:feature_x"


def test_config_store_persists_values(tmp_path: Path):
    store = ConfigStore(tmp_path / "configs.json")
    created = store.set(
        key="settings_notifications",
        value={"enabled": True},
        env="development",
        group="frontend_settings",
        description="notification settings",
    )

    reloaded = ConfigStore(tmp_path / "configs.json")
    fetched = reloaded.get("development", "settings_notifications", "frontend_settings")

    assert created["value"] == {"enabled": True}
    assert fetched is not None
    assert fetched["value"] == {"enabled": True}
    assert fetched["version"] == 1

    updated = reloaded.update("development", "settings_notifications", {"enabled": False}, "frontend_settings")
    assert updated["value"] == {"enabled": False}
    assert updated["version"] == 2
