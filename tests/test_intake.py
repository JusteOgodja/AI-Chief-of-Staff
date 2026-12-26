import json
import sqlite3

from backend.storage.intake import SCHEMA, reviews
from backend.agents.intake import scan


def write(root, name, mid, body, offer="test-esim"):
    (root / name).write_text(json.dumps({"message_id": mid, "offer_id": offer, "body": body}),
                             encoding="utf-8")


def model(body):
    if "No announcement" in body:
        return '{"facts":[]}'
    return json.dumps({"facts": [{"field": "data_gb", "value": body.split(": ")[1],
                                  "quote": body}]})


def test_agent_watches_new_input_and_persists_evidence(tmp_path):
    db = tmp_path / "state.sqlite3"
    conn = sqlite3.connect(db)
    conn.executescript(SCHEMA)
    write(tmp_path, "01.json", "quote", "Published allowance: 10 GB")
    assert scan(conn, tmp_path, model) == {"processed": 1}
    assert reviews(conn) == []
    conn.close()
    write(tmp_path, "02.json", "update", "Supplier correction: 5 GB")
    write(tmp_path, "03.json", "same", "Another offer: 2 GB", offer="other")
    write(tmp_path, "04.json", "update", "Supplier correction: 5 GB")
    with sqlite3.connect(db) as conn:
        assert scan(conn, tmp_path, model) == {"processed": 2, "duplicate": 1}
        item, = reviews(conn)
        assert item["previous_id"] == "quote" and item["message_id"] == "update"
        assert item["previous_quote"] == "Published allowance: 10 GB"
        assert item["new_quote"] == "Supplier correction: 5 GB"
        assert item["status"] == "pending_review"
        assert scan(conn, tmp_path, lambda _: 1 / 0) == {}
    conn.close()


def test_reject_unverifiable_output_and_do_not_retry_forever(tmp_path):
    with sqlite3.connect(":memory:") as conn:
        conn.executescript(SCHEMA)
        write(tmp_path, "a.json", "a", "Unrelated text")
        write(tmp_path, "b.json", "b", "No announcement")
        (tmp_path / "c.json").write_text("not JSON", encoding="utf-8")

        def unreliable(body):
            if "Unrelated" in body:
                return model("Made-up quote: 1 GB")
            return model(body)

        assert scan(conn, tmp_path, unreliable) == {"failed": 1, "no_claims": 1, "invalid": 1}
        assert conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0] == 0
        assert scan(conn, tmp_path, unreliable) == {}
    conn.close()


def test_provider_outage_never_falls_back_or_creates_facts(tmp_path):
    with sqlite3.connect(":memory:") as conn:
        conn.executescript(SCHEMA)
        write(tmp_path, "a.json", "a", "New allowance: 5 GB")

        def unavailable(_):
            raise RuntimeError("service unavailable")

        assert scan(conn, tmp_path, unavailable) == {"failed": 1}
        assert conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 0
        assert reviews(conn) == []
    conn.close()


def test_release_profile_reports_transition_and_isolates_candidates(tmp_path):
    with sqlite3.connect(":memory:") as conn:
        conn.executescript(SCHEMA)
        write(tmp_path, "01.json", "open", "Calling a vote", offer="rc0")
        write(tmp_path, "02.json", "opinion", "I vote -1", offer="rc0")
        write(tmp_path, "03.json", "cancel", "The vote is cancelled", offer="rc0")
        write(tmp_path, "04.json", "pass", "The new vote has passed", offer="rc1")

        def extractor(body):
            status = {"Calling a vote": "opened", "The vote is cancelled": "cancelled",
                      "The new vote has passed": "approved"}.get(body)
            return json.dumps({"facts": [{"field": "release_vote", "value": status,
                                          "quote": body}] if status else []})

        assert scan(conn, tmp_path, extractor, fields=("release_vote",)) == {
            "processed": 3, "no_claims": 1
        }
        item, = reviews(conn)
        assert (item["previous_value"], item["new_value"]) == ("opened", "cancelled")
        assert "passed vote does not establish publication" in item["recommendation"]
    conn.close()


def test_release_evidence_from_old_quote_does_not_count(tmp_path):
    with sqlite3.connect(":memory:") as conn:
        conn.executescript(SCHEMA)
        write(tmp_path, "01.json", "reply", "Thanks!\n> Calling a vote")
        result = {"facts": [{"field": "release_vote", "value": "opened", "quote": "Calling a vote"}]}
        assert scan(conn, tmp_path, lambda _: json.dumps(result), fields=("release_vote",)) == {"failed": 1}
        assert reviews(conn) == []
    conn.close()


def test_attested_sources_require_time_and_preserve_newer_canonical_observation(tmp_path):
    def add(name, mid, body, verified=None, effective=None):
        data = {"message_id":mid, "offer_id":"timed-plan", "body":body}
        if verified is not None:
            data["source_verified"] = verified
        if effective is not None:
            data["effective_at"] = effective
        (tmp_path / name).write_text(json.dumps(data),encoding="utf-8")
    add("01.json","first","Allowance: 10 GB",True,"2020-01-05T09:30:00Z")
    add("02.json","stale","Allowance: 4 GB",True,"2020-01-03T09:30:00Z")
    add("03.json","equal-conflict","Allowance: 9 GB",True,"2020-01-05T10:30:00+01:00")
    add("04.json","future","Allowance: 17 GB",True,"2500-01-05T09:30:00Z")
    add("05.json","spoof","Allowance: 80 GB",False,"2020-01-06T09:30:00Z")
    add("06.json","missing","Allowance: 80 GB")
    add("07.json","new","Allowance: 12 GB",True,"2020-01-06T09:30:00Z")
    add("08.json","new","Allowance: 12 GB",True,"2020-01-06T09:30:00Z")
    add("09.json","new","Allowance: 12 GB",True,"2020-01-07T09:30:00Z")
    calls=[]
    def extractor(body):
        calls.append(body)
        return model(body)
    with sqlite3.connect(":memory:") as conn:
        conn.executescript(SCHEMA)
        assert scan(conn,tmp_path,extractor,require_verified_source=True) == {
            "processed":2,"pending_review":5,"duplicate":1,"invalid":1}
        assert conn.execute("SELECT message_id,value FROM facts ORDER BY rowid").fetchall() == [
            ("first","10 GB"),("new","12 GB")]
        alert,=reviews(conn)
        assert (alert["previous_id"],alert["message_id"]) == ("first","new")
        assert len(calls) == 4  # first, stale, equal/conflict, new; no provider for unverified/future.
        assert scan(conn,tmp_path,extractor,require_verified_source=True) == {}
        assert len(calls) == 4


def test_legacy_unattested_source_cannot_supersede_verified(tmp_path):
    first = {"message_id":"first", "offer_id":"test-esim", "body":"Allowance: 10 GB",
             "source_verified":True,"effective_at":"2020-01-05T09:30:00Z"}
    (tmp_path/"01.json").write_text(json.dumps(first),encoding="utf-8")
    write(tmp_path,"02.json","legacy","Allowance: 1 GB")
    with sqlite3.connect(":memory:") as conn:
        conn.executescript(SCHEMA)
        assert scan(conn,tmp_path,model) == {"processed":1,"pending_review":1}
        assert conn.execute("SELECT value FROM facts").fetchall() == [("10 GB",)]
