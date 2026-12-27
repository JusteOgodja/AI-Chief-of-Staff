"""Smoke test an actual public deployment or the local container."""
import argparse
import json
import re
from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.request import Request, urlopen


def check(base, hosted=None):
    def get(path):
        return urlopen(urljoin(base, path), timeout=20)

    with get("/") as response:
        page = response.read().decode()
        assert "AI Chief of Staff" in page
        assert "connect-src 'self'" in response.headers["Content-Security-Policy"]
    # Ensure the actual built script, not just the HTML shell, is served.
    assets = re.findall(r'src="(/assets/[^"]+\.js)"', page)
    assert assets
    for asset in assets:
        with get(asset) as response:
            assert "javascript" in response.headers["Content-Type"]
            source = response.read().decode()
            assert "Synthetic, read-only research demo" in source and "reference labels, not a live model" in source
            assert "Decision intelligence workspace" in source and "Actual hosted inference result" in source

    with get("/api/health") as response:
        assert json.load(response)["graph_nodes"] == 38
    with get("/review") as response:
        assert "AI Chief of Staff" in response.read().decode()
    with get("/api/intake/review-queue") as response:
        replay = json.load(response)
        assert replay["mode"] == "synthetic_oracle_replay"
        assert replay["replay"]["files"] == 18
        assert replay["replay"]["replay_mutations"] == 0
        assert replay["total"] == 7

    request = Request(urljoin(base, "/api/query"), data=b'{"query":"What is the current truth?"}',
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=20) as response:
        query = json.load(response)
        assert query["orchestration"]["agent_used"] == "Memory Agent"
        assert query["results"]
    for path in ("/api/unknown", "/openapi.json", "/.env", "/backend/api/main.py"):
        try:
            with get(path):
                raise AssertionError(f"Unexpected public path: {path}")
        except HTTPError as exc:
            assert exc.code == 404
    if hosted:
        with get("/api/live-demo/a3") as response:
            body = json.load(response)
            assert body["sample_id"] == "a3"
            assert body["replay_same_state"]
            if hosted == "live":
                assert body["mode"] == "groq_inference", body["fallback_reason"]
                assert body["model"] == "openai/gpt-oss-20b" and body["generated_at"]
            else:
                assert body["mode"] == "reference_replay" and body["model"] is None
            for fact in body["facts"]:
                assert fact["quote"] in body["source"]
            print("Hosted sample:", body["mode"], body["state"], body["generated_at"])
        try:
            with get("/api/live-demo/a1?prompt=ignored"):
                raise AssertionError("Unexpected arbitrary input")
        except HTTPError as exc:
            assert exc.code == 400
    print("Public demo smoke passed: frontend asset, graph, query, synthetic replay, route isolation.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:10000")
    parser.add_argument("--hosted", choices=["live", "replay"], help="Optional isolated sample check")
    args = parser.parse_args()
    check(args.url, args.hosted)
