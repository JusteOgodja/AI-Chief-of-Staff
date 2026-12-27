"""Public-mode boundaries and real synthetic replay tests."""
import hashlib

from fastapi.testclient import TestClient

from backend.api import main as local_api
from backend.api.public_demo import create_public_app
from backend.config.paths import DEMO_DIR


def test_demo_ignores_runtime_and_provider_configuration(tmp_path, monkeypatch):
    frontend = tmp_path / "dist"
    (frontend / "assets").mkdir(parents=True)
    (frontend / "index.html").write_text("<html>public demo</html>", encoding="utf-8")
    (frontend / "assets" / "index.js").write_text("export {};", encoding="utf-8")
    private = tmp_path / "private"
    private.write_text("PRIVATE_MARKER", encoding="utf-8")
    monkeypatch.setenv("AI_CHIEF_GRAPH_PATH", str(private))
    monkeypatch.setenv("AI_CHIEF_TRUTH_PATH", str(private))
    monkeypatch.setenv("AI_CHIEF_PUBLIC_REVIEW_DB", str(private))
    monkeypatch.setenv("OPENAI_API_KEY", "not-used")
    monkeypatch.setattr(local_api, "orchestrator", object())
    before = {p: hashlib.sha256(p.read_bytes()).digest()
              for p in (DEMO_DIR / "graph.json", DEMO_DIR / "truth.json")}

    with TestClient(create_public_app(frontend)) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["graph_nodes"] == 38
        nodes = client.get("/api/graph/nodes?limit=100").json()
        assert len(nodes["nodes"]) == 38
        edges = client.get("/api/graph/edges").json()
        assert len(edges["edges"]) == 69
        query = client.post("/api/query", json={"query": "What is the current truth?"})
        assert query.status_code == 200
        assert query.json()["orchestration"]["agent_used"] == "Memory Agent"
        assert query.json()["results"] and all(row["source"] for row in query.json()["results"])
        assert client.get("/api/changes?hours=99999999999999").status_code == 422
        assert client.post("/api/query", json={"query": "x" * 9000}).status_code == 413
        # ASGI proxies may omit Content-Length. The same limit applies to
        # actual streamed bytes and valid chunked requests still work.
        chunked = client.post("/api/query", content=iter([b'{"query":"What is ', b'the current truth?"}']),
                              headers={"Content-Type": "application/json"})
        assert chunked.status_code == 200 and chunked.json()["results"]
        assert client.post("/api/query", content=iter([b"x" * 4096, b"x" * 4096, b"x"]),
                           headers={"Content-Type": "application/json"}).status_code == 413
        queue = client.get("/api/intake/review-queue").json()
        assert queue["mode"] == "synthetic_oracle_replay"
        assert queue["total"] == len(queue["items"]) == 7
        assert queue["replay"] == {
            "files": 18, "states": {"processed": 9, "pending_review": 7, "no_claims": 2},
            "accepted_facts": 18, "transitions": 7, "replay_mutations": 0,
        }
        assert all(item["quote"] and "PRIVATE_MARKER" not in item["quote"] for item in queue["items"])
        assert client.post("/api/intake/review-queue").status_code == 405
        assert client.post("/api/intake/run", json={}).status_code == 404
        assert client.get("/api/intake/review-queue").json() == queue
        assert "access-control-allow-origin" not in client.get(
            "/api/health", headers={"Origin": "https://unrelated.example"}
        ).headers
        for route in ("/", "/graph", "/agent", "/changes", "/conflicts", "/review"):
            response = client.get(route)
            assert response.status_code == 200
            assert "public demo" in response.text
            assert "connect-src 'self'" in response.headers["Content-Security-Policy"]
        assert client.get("/assets/index.js").status_code == 200
        for route in ("/api/unknown", "/docs", "/openapi.json", "/.env", "/backend/api/main.py",
                      "/examples/dashboard/truth.json", "/runtime/processed/intake.sqlite3"):
            assert client.get(route).status_code == 404
    assert private.read_text(encoding="utf-8") == "PRIVATE_MARKER"
    assert all(hashlib.sha256(p.read_bytes()).digest() == digest for p, digest in before.items())
