from services.agent.template import store


def test_template_store_persists_templates(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "TEMPLATE_STORE_FILE", tmp_path / "templates.json")

    created = store.create_template_record({"name": "课程Agent", "type": "tutor", "config": {"llm": "kimi"}})
    templates = store.load_templates()

    assert any(item["id"] == created["id"] for item in templates)
