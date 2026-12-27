"""The hosted experiment can only run frozen synthetic samples."""
import json

from fastapi.testclient import TestClient

from backend.api import live_demo
from backend.api.public_demo import create_public_app


def fake_dist(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>public</html>")
    return tmp_path


def test_no_secret_or_network_and_only_fixed_inputs(monkeypatch, tmp_path):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(live_demo.requests, "Session", lambda: (_ for _ in ()).throw(AssertionError("network")))
    with TestClient(create_public_app(fake_dist(tmp_path))) as client:
        response = client.get("/api/live-demo/a1")
        body = response.json()
        assert response.status_code == 200
        assert body["mode"] == "reference_replay" and body["fallback_reason"] == "not_configured"
        assert body["model"] is None and body["generated_at"] is None
        assert body["facts"] and body["replay_same_state"]
        assert client.get("/api/live-demo/a2").status_code == 404
        assert client.get("/api/live-demo/a1?prompt=hello").status_code == 400
        assert client.request("GET", "/api/live-demo/a1", json={"prompt": "private"}).status_code == 400
        assert client.get("/api/live-demo/a1", headers={"Authorization": "test"}).status_code == 400
        assert client.post("/api/live-demo/a1", json={}).status_code == 405
        assert client.get("/api/live-demo/a1", headers={"Sec-Fetch-Site":"cross-site"}).status_code == 400


class MockResponse:
    status_code = 200

    def __init__(self, content, model=live_demo.MODEL):
        self.content = content
        self.model = model

    def __enter__(self): return self
    def __exit__(self, *_): pass
    def iter_content(self, _):
        yield json.dumps({"model": self.model, "choices": [{"finish_reason":"stop",
                           "message":{"content":json.dumps(self.content)}}]}).encode()


def patch_network(monkeypatch, response):
    calls = []
    class Session:
        def __enter__(self): return self
        def __exit__(self, *_): pass
        def post(self, url, **kwargs):
            assert url == live_demo.URL
            assert self.trust_env is False and kwargs["allow_redirects"] is False
            assert kwargs["json"]["max_completion_tokens"] == 700
            assert "tools" not in kwargs["json"]
            assert kwargs["json"]["response_format"]["json_schema"]["strict"]
            calls.append(kwargs["json"])
            return response
    monkeypatch.setattr(live_demo.requests, "Session", Session)
    return calls


def test_success_and_cache_mixed_review_evidence(monkeypatch, tmp_path):
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-real")
    response = MockResponse({"facts":[{"field":"price","value":"18.50 EUR",
                                      "quote":"Confirmed standard price: EUR 18,50."}]})
    calls = patch_network(monkeypatch, response)
    with TestClient(create_public_app(fake_dist(tmp_path))) as client:
        assert not calls
        first = client.get("/api/live-demo/a3")
        second = client.get("/api/live-demo/a3")
        assert first.status_code == 200 and second.json() == first.json()
        result = first.json()
        assert result["mode"] == "groq_inference" and result["model"] == live_demo.MODEL
        assert result["generated_at"] and result["state"] == "pending_review"
        assert result["facts"] == [{"field":"price","value":"18.5 EUR",
                                    "quote":"Confirmed standard price: EUR 18,50."}]
        assert "25 GB" in result["pending"][0]["quote"]
        assert "s-maxage=" in first.headers["Cache-Control"]
        assert len(calls) == 1
        msg = json.loads(calls[0]["messages"][1]["content"])["message"]
        assert "18,50" in msg and "25 GB" not in msg
        assert "test-key-not-real" not in first.text


def test_quota_cooldown_and_fallback(monkeypatch):
    response = MockResponse({})
    response.status_code = 429
    calls = patch_network(monkeypatch, response)
    service = live_demo.HostedDemo("test-key", clock=lambda: 100.0)
    result, _ = service.run("a1")
    assert result["mode"] == "reference_replay" and result["fallback_reason"] == "free_quota"
    second, _ = service.run("b3")
    assert second["fallback_reason"] == "free_quota" and len(calls) == 1
    assert result["generated_at"] is None and result["model"] is None


def test_invalid_model_never_labelled_live(monkeypatch):
    calls = patch_network(monkeypatch, MockResponse({"facts":[]}, model="other-model"))
    service = live_demo.HostedDemo("test-key")
    result, _ = service.run("a3")
    assert result["mode"] == "reference_replay" and len(calls) == 1
    assert result["model"] is None


def test_busy_instance_does_not_invoke_model(monkeypatch):
    calls = patch_network(monkeypatch, MockResponse({"facts":[]}))
    service = live_demo.HostedDemo("test-key")
    with service.lock:
        result, ttl = service.run("a1")
    assert result["fallback_reason"] == "busy" and ttl == 0 and not calls
