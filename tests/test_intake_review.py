import json
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from backend.storage.intake import connect, reviews
from backend.agents.intake import scan
from backend.agents.release_votes import ReleaseVoteExtractor
from backend.api.main import app

ENV = "AI_CHIEF_PUBLIC_REVIEW_DB"


def test_pending_proposal_is_visible_but_does_not_update_official_facts(tmp_path, monkeypatch):
    db_path = tmp_path / "review.sqlite3"
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    text = ("Subject: [RESULT] [VOTE] Final tally\n\n"
            "The ballot has closed. We can go ahead with the release.")
    payload = {"message_id": "source-1", "offer_id": "demo-candidate", "body": text}
    (inbox / "a.json").write_text(json.dumps(payload), encoding="utf-8")
    model = ReleaseVoteExtractor(lambda _: json.dumps({"facts": [{
        "field": "release_vote", "value": "approved",
        "quote": "We can go ahead with the release."
    }]}))

    with closing(connect(db_path)) as conn:
        assert scan(conn, inbox, model, fields=("release_vote",)) == {"pending_review": 1}
        assert scan(conn, inbox, model, fields=("release_vote",)) == {}
        assert reviews(conn) == []
        assert conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0] == 0

    monkeypatch.setenv(ENV, str(db_path))
    client = TestClient(app)
    payload = client.get("/api/intake/review-queue").json()
    assert payload["enabled"] and payload["total"] == 1
    row, = payload["items"]
    assert row["message_id"] == "source-1" and row["scope"] == "demo-candidate"
    assert row["quote"] == "We can go ahead with the release."
    assert row["proposed_status"] == "approved"
    assert "body" not in row
    assert client.post("/api/intake/review-queue", json=row).status_code == 405
    assert client.get("/api/intake/review-queue?limit=101").status_code == 422


def test_unknown_formal_message_remains_visible_when_model_unavailable(tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    message = {"message_id": "msg", "offer_id": "scope", "body": "Subject: [RESULT] [VOTE] final\n\nUnusual wording."}
    (inbox / "a.json").write_text(json.dumps(message), encoding="utf-8")

    def offline(_):
        raise RuntimeError("provider response not available")

    with closing(connect(tmp_path / "state.sqlite3")) as conn:
        assert scan(conn, inbox, ReleaseVoteExtractor(offline), fields=("release_vote",)) == {"pending_review": 1}
        assert conn.execute("SELECT proposed_status,quote FROM pending_interpretations").fetchone() == (None, None)
        assert conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0] == 0


@pytest.mark.parametrize("setting, expected, status", [
    (None, False, 200),
    ("relative.sqlite3", None, 503),
])
def test_review_database_is_opt_in(monkeypatch, setting, expected, status):
    if setting:
        monkeypatch.setenv(ENV, setting)
    else:
        monkeypatch.delenv(ENV, raising=False)
    response = TestClient(app).get("/api/intake/review-queue")
    assert response.status_code == status
    if status == 200:
        assert response.json() == {"enabled": expected, "items": [], "total": 0}
