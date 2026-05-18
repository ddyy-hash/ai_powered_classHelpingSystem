from services.knowledge.research.index_registry import (
    get_index_registry_status,
    resolve_index_family_for_route,
)


def test_index_registry_contains_legacy_and_research_families():
    status = get_index_registry_status()

    assert "legacy_dense" in status["families"]
    assert "research_dense" in status["families"]
    assert status["families"]["legacy_dense"]["embedding_dim"] == 384
    assert status["families"]["research_dense"]["embedding_dim"] == 1024


def test_resolve_index_family_for_route_switches_to_research_family():
    fast_family = resolve_index_family_for_route("fast")
    precise_family = resolve_index_family_for_route("precise")

    assert fast_family["index_family"] == "research_dense"
    assert precise_family["embedding_dim"] == 1024

