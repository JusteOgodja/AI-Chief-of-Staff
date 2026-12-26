import json
from contextlib import closing

import pytest

from backend.agents.esim_guard import EsimGuardedExtractor, canonical, screen
from backend.storage.intake import connect, reviews
from backend.agents.intake import scan


def put(inbox, name, mid, text, offer="fictional-plan"):
    (inbox / name).write_text(json.dumps({"message_id": mid, "offer_id": offer, "body": text}),
                             encoding="utf-8")


@pytest.mark.parametrize(("wording", "contains"), [
    ("Draft proposal: increase data to 30 GB, subject to approval.", "30 GB"),
    ("The approved weekend-only offer will be 22 EUR.", "22 EUR"),
    ("A temporary quota of 30 GB is being trialed for two days.", "30 GB"),
    ("Subject: Pending approval\n\nPrice: 13 USD.", "13 USD"),
    ("The plan is discontinued as of Monday.", "discontinued"),
])
def test_pending_messages_do_not_call_model_or_write_facts(tmp_path, wording, contains):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    put(inbox, "01.json", "proposal", wording)

    def should_not_run(_):
        pytest.fail("No model call for purely provisional data")

    with closing(connect(tmp_path / "test.sqlite")) as conn:
        assert scan(conn, inbox, EsimGuardedExtractor(should_not_run)) == {"pending_review": 1}
        assert scan(conn, inbox, EsimGuardedExtractor(should_not_run)) == {}
        assert conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0] == 0
        (quote,) = conn.execute("SELECT quote FROM pending_interpretations").fetchone()
        assert contains in quote and quote in wording
        assert reviews(conn) == []


def test_mixed_message_accepts_confirmed_fact_but_not_draft(tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    put(inbox, "01.json", "start", "Current allowance is 10 GB; standard price is 18 USD.")
    put(inbox, "02.json", "mixed", "Confirmed standard price is USD 20. Draft quota is 30 GB, not yet approved.")
    put(inbox, "03.json", "replay", "Current price is USD 20.00, unchanged.")

    def model(text):
        assert "30 GB" not in text
        data = []
        for field, value, anchor in (
            ("data_gb", "10 GB", "Current allowance is 10 GB;"),
            ("price", "18 USD", "standard price is 18 USD."),
            ("price", "20 USD", "Confirmed standard price is USD 20."),
            ("price", "20.00 USD", "Current price is USD 20.00, unchanged."),
        ):
            if anchor in text:
                data.append({"field": field, "value": value, "quote": anchor})
        return json.dumps({"facts": data})

    with closing(connect(tmp_path / "test.sqlite")) as conn:
        assert scan(conn, inbox, EsimGuardedExtractor(model)) == {"processed": 2, "pending_review": 1}
        delta, = reviews(conn)
        assert (delta["field"], delta["previous_value"], delta["new_value"]) == ("price", "18 USD", "20 USD")
        assert delta["message_id"] == "mixed"
        assert conn.execute("SELECT field,value FROM facts WHERE message_id='mixed'").fetchall() == [
            ("price", "20 USD")
        ]
        (quote,) = conn.execute("SELECT quote FROM pending_interpretations").fetchone()
        assert "30 GB" in quote


def test_quoted_old_values_and_unrelated_claim_rejected(tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    put(inbox, "01.json", "history", "Thanks for the update.\nOn Monday, Partner wrote:\n> The price is 9 EUR.")
    put(inbox, "02.json", "actual", "The standard validity changes from 7 days to 14 days.")

    def model(text):
        assert "9 EUR" not in text
        return json.dumps({"facts": [{"field": "validity_days", "value": "7 days", "quote": text}]})

    with closing(connect(tmp_path / "test.sqlite")) as conn:
        assert scan(conn, inbox, EsimGuardedExtractor(model)) == {"no_claims": 1, "pending_review": 1}
        assert conn.execute("SELECT quote FROM pending_interpretations WHERE message_id='actual'").fetchone() == (
            "The standard validity changes from 7 days to 14 days.",)
        assert conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0] == 0


def test_normalization_never_guesses_currency():
    assert canonical("price", "USD 25.00") == "25 USD"
    assert canonical("price", "25,00 EUR") == "25 EUR"
    assert canonical("price", "$25") is None
    assert canonical("data_gb", "500 MB") == "0.5 GB"
    assert screen("Our confirmed price is GBP 17.00. We do not apply the hypothetical 12 GBP.") == (
        ["Our confirmed price is GBP 17.00."], None
    )


def test_envelope_headers_do_not_hide_current_body():
    message = ("Subject: Permanent allowance\n"
               "From: Synthetic Operations <ops@example.invalid>\n\n"
               "The current allowance is 9 GB.\n\n"
               "From: A previous conversation\nThe previous allowance was 7 GB.")
    assert screen(message) == (["The current allowance is 9 GB."], None)


def test_from_after_blank_line_is_not_treated_as_current_envelope():
    message = ("Subject: Re: Existing offer\n\n"
               "From: A previous conversation\nThe suggested allowance is 20 GB.")
    assert screen(message) == ([], None)


def test_multi_sentence_conflict_keeps_other_offer_field_and_baseline(tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    put(inbox, "01.json", "start", "Current allowance: 4 GB.")
    put(inbox, "02.json", "conflict", "The distributor sheet shows 6 GB; the checkout export still shows 4 GB and may be cached. We cannot confirm which allowance applies. No new term is authorized until we reconcile the two views.")
    put(inbox, "03.json", "resolved", "Reconciliation is complete and the standard offer now includes 5 GB.")

    def model(text):
        assert "6 GB" not in text
        value = "4 GB" if "4 GB" in text else "5 GB"
        return json.dumps({"facts": [{"field": "data_gb", "value": value, "quote": text}]})

    with closing(connect(tmp_path / "test.sqlite")) as conn:
        assert scan(conn, inbox, EsimGuardedExtractor(model)) == {"processed": 2, "pending_review": 1}
        assert conn.execute("SELECT value FROM facts WHERE message_id='conflict'").fetchall() == []
        assert conn.execute("SELECT quote FROM pending_interpretations WHERE message_id='conflict'").fetchone() == (
            "We cannot confirm which allowance applies.",)
        alert, = reviews(conn)
        assert (alert["previous_id"], alert["previous_value"], alert["new_value"]) == ("start", "4 GB", "5 GB")


def test_draft_subject_only_scopes_the_proposal_and_not_confirmed_price(tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    put(inbox, "01.json", "proposal", "Subject: Budget discussion\nFrom: partner@example.invalid\n\nCommercial has sketched a possible 17 GB plan at EUR 16.00 for next quarter, subject to sign-off. This is still a proposal; the offer has not changed.")
    put(inbox, "02.json", "mixed", "Subject: Receipts and a separate draft amendment\nFrom: partner@example.invalid\n\nThe public rate for the standing offer is now EUR 13.50, tax included. Channel partners received a draft for a 21-day extension; that extension is still awaiting approval for the standing offer.")

    def omitted(text):
        assert "EUR 16.00" not in text
        assert "21-day" not in text
        return '{"facts":[]}'

    with closing(connect(tmp_path / "test.sqlite")) as conn:
        assert scan(conn, inbox, EsimGuardedExtractor(omitted)) == {"pending_review": 2}
        assert conn.execute("SELECT message_id,field,value FROM facts").fetchall() == [("mixed", "price", "13.5 EUR")]
        assert conn.execute("SELECT count(*) FROM pending_interpretations").fetchone() == (2,)


def test_repeated_incompatible_confirmed_values_do_not_pick_first(tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    put(inbox, "01.json", "conflict", "The confirmed quota is 3 GB. The confirmed quota is 6 GB. The standard price is EUR 9.")

    def model(text):
        assert "3 GB" not in text and "6 GB" not in text
        return '{"facts":[]}'

    with closing(connect(tmp_path / "test.sqlite")) as conn:
        assert scan(conn, inbox, EsimGuardedExtractor(model)) == {"pending_review": 1}
        assert conn.execute("SELECT field,value FROM facts").fetchall() == [("price", "9 EUR")]


def test_semantic_field_support_excludes_fees_usage_and_nonoffer_dates(tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    put(inbox, "01.json", "message", "The confirmed standard price is EUR 9. Partner fee: EUR 5 per sale. Usage balance: 2 GB. Support response deadline is 7 days.")

    def model(text):
        return json.dumps({"facts":[
            {"field":"price","value":"9 EUR","quote":"The confirmed standard price is EUR 9."},
            {"field":"data_gb","value":"2 GB","quote":"Usage balance: 2 GB."},
            {"field":"validity_days","value":"7 days","quote":"Support response deadline is 7 days."},
        ]})

    with closing(connect(tmp_path / "test.sqlite")) as conn:
        assert scan(conn, inbox, EsimGuardedExtractor(model)) == {"processed": 1}
        assert conn.execute("SELECT field,value FROM facts").fetchall() == [("price", "9 EUR")]
