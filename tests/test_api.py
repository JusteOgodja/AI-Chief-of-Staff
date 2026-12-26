import pytest
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.api import main as api_main
from backend.config.paths import DEMO_DIR
from backend.graph.builder import graph_to_json, load_graph_from_json


@pytest.fixture(autouse=True)
def use_original_synthetic_demo(monkeypatch):
    # Baseline counts are for the committed demo regardless of a developer's local runtime data.
    monkeypatch.setenv('AI_CHIEF_GRAPH_PATH', str(DEMO_DIR / 'graph.json'))
    monkeypatch.setenv('AI_CHIEF_TRUTH_PATH', str(DEMO_DIR / 'truth.json'))
    monkeypatch.setattr(api_main, 'orchestrator', None)


def test_health_and_graph_counts():
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "healthy"
        stats = client.get("/api/graph/stats").json()
        assert stats["total_nodes"] == 38
        assert stats["total_edges"] == 69
        assert stats["total_nodes"] == health.json()["graph_nodes"]


def test_edges_join_to_node_ids():
    with TestClient(app) as client:
        ids = {n["id"] for n in client.get("/api/graph/nodes?limit=100").json()["nodes"]}
        response = client.get("/api/graph/edges")
        assert response.status_code == 200
        data = response.json()
        assert data["total_count"] == len(data["edges"]) == 69
        for edge in data["edges"]:
            assert edge["source"] in ids and edge["target"] in ids
            assert edge["edge_type"] in {"communicates_with", "mentions_topic", "decided_on"}
            assert edge["weight"] > 0
        assert len(client.get("/api/graph/edges?limit=3").json()["edges"]) == 3


def test_query_routing_and_validation():
    with TestClient(app) as client:
        response = client.post("/api/query", json={"query": "  What changed today?  "})
        assert response.status_code == 200
        assert response.json()["answer"]
        assert response.json()["orchestration"]["agent_used"]
        assert client.post("/api/query", json={"query": "  "}).status_code == 422
        assert client.post("/api/query", json={"query": "a" * 2001}).status_code == 422
        assert client.get("/api/graph/nodes?limit=-1").status_code == 422


def test_conflicts_and_overload_contracts():
    with TestClient(app) as client:
        conflicts = client.post("/api/conflicts/detect")
        assert conflicts.status_code == 200
        assert conflicts.json()["conflicts_found"] == len(conflicts.json()["conflicts"])
        response = client.get("/api/overload/nobody@example.invalid")
        assert response.status_code == 200
        assert response.json()["is_overloaded"] is False


def test_graph_round_trip_preserves_edge_types(tmp_path):
    from networkx import DiGraph

    graph = DiGraph()
    graph.add_edge("a", "b", edge_type="communicates_with", weight=4)
    path = tmp_path / "sample.json"
    graph_to_json(graph, path)
    restored = load_graph_from_json(path)
    assert restored["a"]["b"] == {"edge_type": "communicates_with", "weight": 4}
