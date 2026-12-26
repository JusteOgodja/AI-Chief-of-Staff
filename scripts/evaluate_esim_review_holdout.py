"""Measure the guarded eSIM intake on the frozen, fictional review holdout."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from backend.agents.contracts import FIELDS, Message
from backend.providers.intake import OllamaExtractor
from backend.storage.intake import connect, reviews
from backend.agents.intake import scan
from scripts.evaluate_esim_benchmark import canonical, norm, ratio, supports_reference


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "benchmarks" / "esim-review-holdout"
OUTPUT = ROOT / "runtime" / "benchmarks" / "esim-review-holdout"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, content):
    path.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def authored_only(body):
    return "\n".join(line for line in body.splitlines() if not line.lstrip().startswith(">"))


def load_frozen_fixture(fixture=FIXTURE):
    gold_path = fixture / "gold.json"
    want = (fixture / "HOLDOUT-GOLD.sha256").read_text(encoding="ascii").split()
    actual = hashlib.sha256(gold_path.read_bytes()).hexdigest()
    if want != [actual, "gold.json"]:
        raise ValueError("Frozen gold digest does not match: no test was run.")
    gold = read_json(gold_path)
    order = [case["filename"] for case in gold["cases"]]
    paths = sorted((fixture / "inbox").glob("*.json"))
    if not order or order != [path.name for path in paths] or len(set(order)) != len(order):
        raise ValueError("Unexpected inbox order or size")
    inbound = {}
    corpus = hashlib.sha256()
    for path, case in zip(paths, gold["cases"]):
        raw = path.read_bytes()
        corpus.update(path.name.encode("ascii") + b"\0" + raw + b"\0")
        message = Message.model_validate_json(raw)
        if message.message_id in inbound or (
            message.message_id, message.offer_id
        ) != (case["message_id"], case["offer_id"]):
            raise ValueError(f"Unexpected source identity: {path.name}")
        if case["expected_state"] not in {"processed", "pending_review", "no_claims"}:
            raise ValueError(f"Unknown gold disposition: {path.name}")
        if bool(case["review_evidence"]) != (case["expected_state"] == "pending_review"):
            raise ValueError(f"Pending gold must have a source anchor: {path.name}")
        if case["expected_state"] == "no_claims" and case["facts"]:
            raise ValueError(f"No-op cannot have accepted facts: {path.name}")
        authored = authored_only(message.body)
        if any(
            f["field"] not in FIELDS or f["evidence"] not in authored for f in case["facts"]
        ) or (case["review_evidence"] and case["review_evidence"] not in authored):
            raise ValueError(f"Gold evidence is not in the authored source: {path.name}")
        inbound[message.message_id] = message
    if (fixture / "HOLDOUT-INBOX.sha256").exists():
        want_corpus = (fixture / "HOLDOUT-INBOX.sha256").read_text(encoding="ascii").split()
        if want_corpus != [corpus.hexdigest(), "inbox"]:
            raise ValueError("Frozen inbox digest does not match")
    return gold, inbound, actual, corpus.hexdigest()


class MeteredProvider:
    """Count provider calls without changing inputs, settings or results."""

    def __init__(self, provider):
        self.provider = provider
        self.message_id = None
        self.calls = Counter()

    def __call__(self, model_input):
        self.calls[self.message_id] += 1
        return self.provider(model_input)


class GoldOracle:
    """Fake provider; exercise the real guard and persistence without model calls."""

    def __init__(self):
        self.case = {}

    def __call__(self, model_input):
        return json.dumps({"facts": [
            {"field": f["field"], "value": f["value"], "quote": f["evidence"]}
            for f in self.case.get("facts", []) if f["evidence"] in model_input
        ]})


def overlap(anchor, quote):
    a, q = norm(anchor or ""), norm(quote or "")
    # Short strings like '21 days' are not independently sufficient evidence
    # that a change was pending. Require meaningful overlap, not just a value.
    return len(q.split()) >= 4 and (q in a or a in q)


def evaluate(gold, inbound, guarded, run, provider_mode, file_digest, corpus_digest, meter, oracle=None, fixture=FIXTURE):
    cases = {case["message_id"]: case for case in gold["cases"]}
    expected_facts = {(mid, f["field"]): f for mid, case in cases.items() for f in case["facts"]}
    expected_pending = {mid: c for mid, c in cases.items() if c["expected_state"] == "pending_review"}
    expected_transitions = {
        (t["offer_id"], t["field"], t["message_id"]): t for t in gold["transitions"]
    }
    forbidden = {(mid, f["field"], canonical(f["field"], f["value"]))
                 for mid, case in cases.items() for f in case["forbidden"]}
    run.mkdir(parents=True, exist_ok=False)
    inbox = run / "inbox"
    inbox.mkdir()
    state_results = []
    with closing(connect(run / "run.sqlite3")) as db:
        for index, case in enumerate(gold["cases"], 1):
            mid = case["message_id"]
            meter.message_id = mid
            # Read fixture bytes, not expected states, into the tested inbox.
            (inbox / case["filename"]).write_bytes((fixture / "inbox" / case["filename"]).read_bytes())
            if oracle:
                oracle.case = case
            counts = scan(db, inbox, guarded, limit=1)
            row = db.execute("SELECT state FROM intake WHERE filename=?", (case["filename"],)).fetchone()
            if sum(counts.values()) != 1 or row is None:
                raise RuntimeError(f"One persisted intake result was required for {case['filename']}")
            state_results.append({"message_id": mid, "expected": case["expected_state"], "actual": row[0]})
            print(f"{index:02d}/{len(cases)} {case['filename']}: {row[0]}", flush=True)

        facts = db.execute(
            "SELECT f.message_id,f.field,f.value,f.quote,m.offer_id FROM facts f "
            "JOIN messages m USING(message_id) ORDER BY f.rowid"
        ).fetchall()
        pending = db.execute(
            "SELECT message_id,scope,reason,quote FROM pending_interpretations ORDER BY rowid"
        ).fetchall()
        observed_alerts = reviews(db)
        meter.message_id = None
        replay = scan(db, inbox, guarded)

    correct_facts = set()
    wrong_facts = []
    forbidden_accepted = []
    exact_fact_quotes = 0
    authored_fact_quotes = 0
    signed_fact_anchors = 0
    latest = {}
    for mid, field, value, quote, offer in facts:
        key = (mid, field)
        latest[offer, field] = (mid, value)
        target = expected_facts.get(key)
        normalized = canonical(field, value)
        exact = quote in inbound[mid].body
        authored = exact and quote in authored_only(inbound[mid].body)
        exact_fact_quotes += int(exact)
        authored_fact_quotes += int(authored)
        correct = target is not None and normalized == canonical(field, target["value"])
        if correct:
            correct_facts.add(key)
            signed_fact_anchors += int(authored and supports_reference(quote, field, value, target["evidence"]))
        else:
            wrong_facts.append({"message_id": mid, "field": field, "value": value, "offer_id": offer})
        if (mid, field, normalized) in forbidden:
            forbidden_accepted.append({"message_id": mid, "field": field, "value": value, "offer_id": offer})

    correct_pending = set()
    extra_pending = []
    wrong_pending_scopes = []
    exact_pending_quotes = set()
    authored_pending_quotes = set()
    labeled_pending_anchors = set()
    alternative_pending_anchors = set()
    for mid, scope, reason, quote in pending:
        target = expected_pending.get(mid)
        if target is None:
            extra_pending.append({"message_id": mid, "scope": scope, "reason": reason})
        elif scope != target["offer_id"]:
            wrong_pending_scopes.append({"message_id": mid, "actual_scope": scope,
                                         "expected_scope": target["offer_id"]})
        else:
            correct_pending.add(mid)
        if quote and quote in inbound[mid].body:
            exact_pending_quotes.add(mid)
            if quote in authored_only(inbound[mid].body):
                authored_pending_quotes.add(mid)
                if target:
                    if overlap(target["review_evidence"], quote):
                        labeled_pending_anchors.add(mid)
                    else:
                        alternative_pending_anchors.add(mid)

    matched_alerts = set()
    correct_prior = set()
    wrong_alerts = []
    for alert in observed_alerts:
        offer, field, mid = alert["offer_id"], alert["field"], alert["message_id"]
        key = (offer, field, mid)
        target = expected_transitions.get(key)
        if (target and key not in matched_alerts
                and canonical(field, alert["previous_value"]) == canonical(field, target["previous_value"])
                and canonical(field, alert["new_value"]) == canonical(field, target["new_value"])):
            matched_alerts.add(key)
            if alert["previous_id"] == target["previous_id"]:
                correct_prior.add(key)
        else:
            wrong_alerts.append({"offer_id": offer, "field": field, "message_id": mid,
                                 "previous_id": alert["previous_id"], "old": alert["previous_value"],
                                 "new": alert["new_value"]})

    retained = []
    for expected in gold["retained_observations"]:
        key = (expected["offer_id"], expected["field"])
        actual = latest.get(key)
        observed_source, observed = actual if actual else (None, None)
        retained.append({
            **expected,
            "observed_source_id": observed_source,
            "observed_value": observed,
            "match": bool(actual and observed_source in expected["acceptable_source_ids"]
                          and canonical(key[1], observed) == canonical(key[1], expected["value"])),
        })

    matched_states = sum(x["expected"] == x["actual"] for x in state_results)
    result = {
        "mode": provider_mode,
        "uses_gold_supplied_fake_extractor": oracle is not None,
        "provider_calls_attempted": sum(meter.calls.values()),
        "provider_calls_by_message": dict(meter.calls),
        "gold_sha256": file_digest,
        "inbox_sha256": corpus_digest,
        "files": len(cases),
        "state_correct": matched_states,
        "expected_states": dict(Counter(c["expected_state"] for c in cases.values())),
        "actual_states": dict(Counter(r["actual"] for r in state_results)),
        "state_mismatches": [x for x in state_results if x["expected"] != x["actual"]],
        "accepted_facts_expected": len(expected_facts),
        "accepted_facts_observed": len(facts),
        "accepted_facts_correct": len(correct_facts),
        "accepted_fact_precision": ratio(len(correct_facts), len(facts)),
        "accepted_fact_recall": ratio(len(correct_facts), len(expected_facts)),
        "accepted_fact_exact_quotes": exact_fact_quotes,
        "accepted_fact_authored_quotes": authored_fact_quotes,
        "accepted_fact_gold_evidence_support": signed_fact_anchors,
        "accepted_facts_wrong_or_extra": wrong_facts,
        "accepted_facts_missing": [
            {"message_id": mid, "field": field, "expected": expected_facts[mid, field]["value"]}
            for mid, field in sorted(set(expected_facts) - correct_facts)
        ],
        "explicitly_forbidden_facts_accepted": forbidden_accepted,
        "pending_expected": len(expected_pending),
        "pending_observed": len(pending),
        "pending_correct": len(correct_pending),
        "pending_missing": sorted(set(expected_pending) - correct_pending),
        "pending_wrong_scope": wrong_pending_scopes,
        "pending_extra": extra_pending,
        "pending_exact_quotes": len(exact_pending_quotes),
        "pending_authored_quotes": len(authored_pending_quotes),
        "pending_labeled_anchor_matches": sorted(labeled_pending_anchors),
        "pending_exact_alternative_anchors_needing_semantic_review": sorted(alternative_pending_anchors),
        "transitions_expected": len(expected_transitions),
        "transitions_observed": len(observed_alerts),
        "transitions_correct": len(matched_alerts),
        "transition_precision": ratio(len(matched_alerts), len(observed_alerts)),
        "transition_recall": ratio(len(matched_alerts), len(expected_transitions)),
        "transitions_correct_previous_source": len(correct_prior),
        "transitions_wrong_previous_source": [
            {"offer_id": offer, "field": field, "message_id": mid,
             "expected_previous_id": expected_transitions[offer, field, mid]["previous_id"]}
            for offer, field, mid in sorted(matched_alerts - correct_prior)
        ],
        "transitions_false_or_wrong": wrong_alerts,
        "transitions_missed": [
            {"offer_id": offer, "field": field, "message_id": mid}
            for offer, field, mid in sorted(set(expected_transitions) - matched_alerts)
        ],
        "retained_checkpoints": retained,
        "retained_correct": sum(x["match"] for x in retained),
        "retained_expected": len(retained),
        "replay_counts": replay,
    }
    write_json(run / "report.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check-fixture", action="store_true", help="Validate the frozen inputs without executing the guard")
    modes.add_argument("--oracle", action="store_true", help="Fake gold-backed provider; plumbing only, not model accuracy")
    modes.add_argument("--ollama", metavar="MODEL", help="Exact locally installed Ollama model name")
    parser.add_argument("--port", type=int, default=11434, help="Loopback Ollama port")
    parser.add_argument("--fixture", type=Path, default=FIXTURE,
                        help="Frozen fixture directory with gold digest and inbox")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Use a valid local port")
    if args.ollama and ("cloud" in args.ollama.casefold() or "/" in args.ollama):
        parser.error("Use an exact locally installed model name, without remote features")
    gold, inbound, file_digest, corpus_digest = load_frozen_fixture(args.fixture)
    if args.check_fixture:
        print(json.dumps({"gold_sha256": file_digest, "inbox_sha256": corpus_digest,
                          "cases": len(inbound), "expected_states": dict(Counter(
                              c["expected_state"] for c in gold["cases"]))}, indent=2))
        return

    from backend.agents.esim_guard import EsimGuardedExtractor

    oracle = GoldOracle() if args.oracle else None
    provider = oracle if oracle is not None else OllamaExtractor(args.ollama, args.port)
    mode = "oracle-plumbing-only" if oracle is not None else f"ollama:{args.ollama}"
    meter = MeteredProvider(provider)
    guarded = EsimGuardedExtractor(meter)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    run = ROOT / "runtime" / "benchmarks" / args.fixture.resolve().name / f"{stamp}-{uuid4().hex[:8]}"
    result = evaluate(gold, inbound, guarded, run, mode, file_digest, corpus_digest, meter, oracle, args.fixture)
    print("Report:", run / "report.json")
    print(json.dumps({k: result[k] for k in (
        "mode", "uses_gold_supplied_fake_extractor", "provider_calls_attempted",
        "files", "state_correct", "actual_states",
        "accepted_facts_expected", "accepted_facts_observed", "accepted_facts_correct",
        "accepted_fact_gold_evidence_support", "pending_expected", "pending_observed",
        "pending_correct", "pending_labeled_anchor_matches", "transitions_expected",
        "transitions_observed", "transitions_correct", "transitions_correct_previous_source",
        "retained_correct", "retained_expected", "replay_counts",
    )}, indent=2))


if __name__ == "__main__":
    main()
