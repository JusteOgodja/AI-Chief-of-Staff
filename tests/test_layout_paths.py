from backend.config import paths
import pytest


def test_demo_and_runtime_snapshot_pairs_are_not_mixed(tmp_path, monkeypatch):
    monkeypatch.delenv("AI_CHIEF_GRAPH_PATH", raising=False)
    monkeypatch.delenv("AI_CHIEF_TRUTH_PATH", raising=False)
    monkeypatch.setattr(paths, "RUNTIME_PROCESSED", tmp_path)
    assert paths.dashboard_paths() == (paths.DEMO_DIR / "graph.json", paths.DEMO_DIR / "truth.json")
    graph = tmp_path / "graph.json"
    graph.write_text("{}")
    with pytest.raises(FileNotFoundError):
        paths.dashboard_paths()
    truth = tmp_path / "truth.json"
    truth.write_text("{}")
    assert paths.dashboard_paths() == (graph, truth)
    monkeypatch.setenv("AI_CHIEF_GRAPH_PATH", str(graph))
    with pytest.raises(ValueError):
        paths.dashboard_paths()
    monkeypatch.setenv("AI_CHIEF_TRUTH_PATH", str(truth))
    assert paths.dashboard_paths() == (graph, truth)


def test_provider_modules_import_without_cycle():
    from backend.providers.enrichment import get_extractor
    from backend.extraction.extractor import get_extractor_from_settings

    extractor, name = get_extractor(provider="none")
    assert name == "heuristic"
    assert extractor("Subject", "Body").raw == {"method": "heuristic"}
    assert callable(get_extractor_from_settings)
