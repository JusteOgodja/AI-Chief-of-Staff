import json
import sqlite3

from agents.intake import SCHEMA, reviews, scan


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
