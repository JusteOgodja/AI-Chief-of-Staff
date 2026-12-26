"""Reproducible offline eSIM intake evaluation; only fictional data.

The oracle checks wiring, persistence and expected transitions. It does not
test semantic extraction. Select --ollama to evaluate a locally running model.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from backend.agents.contracts import FIELDS
from backend.providers.intake import OllamaExtractor
from backend.storage.intake import connect, reviews
from backend.agents.intake import process_file, scan


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "benchmarks" / "esim-benchmark"
SNAPSHOTS = ROOT / "runtime" / "benchmarks" / "esim-benchmark"
_NUMBER = r"[0-9]+(?:[.,][0-9]+)?"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def canonical(field, value):
    """Normalize representational differences; never equate different currencies."""
    text = str(value).strip().upper()
    if field == "price":
        match = re.fullmatch(rf"({_NUMBER})\s*([A-Z]{{3}})|([A-Z]{{3}})\s*({_NUMBER})", text)
        if match:
            val, cur = (match[1], match[2]) if match[1] else (match[4], match[3])
            return Decimal(val.replace(",", ".")), cur
    else:
        unit = {"data_gb": "GB", "validity_days": "DAYS"}.get(field)
        pattern = "DAYS?" if unit == "DAYS" else unit
        match = re.fullmatch(rf"({_NUMBER})\s*{pattern}", text) if pattern else None
        if match:
            return Decimal(match[1].replace(",", ".")), unit
    return "unparsed", text


def ratio(num, denom):
    return round(num / denom, 4) if denom else None


def norm(text):
    return " ".join(text.casefold().split())


def supports_reference(quote, field, value, anchor):
    """Conservative string check, not a comprehensive semantic citation judge."""
    actual, gold = norm(quote), norm(anchor)
    if not (actual in gold or gold in actual):
        return False
    amount, unit = canonical(field, value)
    if amount == "unparsed":
        return False
    # A short subspan must still carry the value and unit, not just match a word.
    if gold in actual:
        return True
    caps = quote.upper()
    unit_pattern = {"DAYS": r"\bDAYS?\b", "GB": r"\bGB\b"}.get(unit, rf"\b{unit}\b")
    values = re.findall(rf"(?<![\w.,])({_NUMBER})(?![.,]?\d)", caps)
    return bool(re.search(unit_pattern, caps)) and any(
        Decimal(v.replace(",", ".")) == amount for v in values
    )


def load_fixture():
    gold = read_json(FIXTURE / "gold.json")
    cases = gold["cases"]
    expected_files = [case["filename"] for case in cases]
    if sorted(expected_files) != expected_files or len(set(expected_files)) != len(expected_files):
        raise ValueError("Fixture order and filenames must be unique and chronological")
    if sorted(p.name for p in (FIXTURE / "inbox").glob("*.json")) != expected_files:
        raise ValueError("Gold and intake fixture filenames differ")
    messages = {}
    oracle = {}
    for case in cases:
        data = read_json(FIXTURE / "inbox" / case["filename"])
        mid = data["message_id"]
        if mid != case["message_id"] or data["offer_id"] != case["offer_id"]:
            raise ValueError(f"Source identity mismatch: {case['filename']}")
        if mid in messages:
            if case["expected_state"] != "duplicate" or data != messages[mid]:
                raise ValueError(f"Unlabeled or inexact duplicate: {mid}")
            continue
        messages[mid] = data
        facts = []
        for f in case["facts"]:
            authored = "\n".join(line for line in data["body"].splitlines()
                                 if not line.lstrip().startswith(">"))
            if f["field"] not in FIELDS or f["evidence"] not in authored:
                raise ValueError(f"Missing authored gold evidence: {mid}")
            facts.append({"field": f["field"], "value": f["value"], "quote": f["evidence"]})
        body = data["body"].strip()
        if body in oracle:
            raise ValueError("Distinct cases unexpectedly share a body")
        oracle[body] = json.dumps({"facts": facts})
    for gap in gold["unsupported_lifecycle_cases"]:
        if gap["evidence"] not in messages[gap["message_id"]]["body"]:
            raise ValueError("Lifecycle gap's evidence disappeared")
    return gold, messages, oracle


def evaluate(extractor, mode, run, limit=None):
    baseline, messages, _ = load_fixture()
    cases = baseline["cases"][:limit]
    ids = {case["message_id"] for case in cases}
    expected_facts = {(case["message_id"], f["field"]): f
                      for case in cases for f in case["facts"]}
    expected_transitions = {(x["offer_id"], x["field"], x["message_id"]): x
                            for x in baseline["transitions"] if x["message_id"] in ids}
    observed_states = Counter()
    wrong_states = []
    run.mkdir(parents=True, exist_ok=False)
    inbox = run / "inbox"
    inbox.mkdir()
    with closing(connect(run / "run.sqlite3")) as db:
        for index, case in enumerate(cases, 1):
            filename = case["filename"]
            write_json(inbox / filename, messages[case["message_id"]])
            state = process_file(db, inbox / filename, extractor)
            observed_states[state] += 1
            if state != case["expected_state"]:
                wrong_states.append({"file": filename, "expected": case["expected_state"], "actual": state})
            print(f"{index:02d}/{len(cases):02d} {filename}: {state}", flush=True)

        fact_rows = db.execute(
            "SELECT f.message_id, f.field, f.value, f.quote, m.offer_id "
            "FROM facts f JOIN messages m USING(message_id) ORDER BY f.rowid"
        ).fetchall()
        alerts = reviews(db)
        latest = {(scope, field): (mid, value) for mid, field, value, _, scope in fact_rows}

        exact_quotes = 0
        reference_support = 0
        right_facts = set()
        false_facts = []
        for mid, field, value, quote, scope in fact_rows:
            key = mid, field
            exact = quote in messages[mid]["body"]
            exact_quotes += int(exact)
            target = expected_facts.get(key)
            right = target and canonical(field, value) == canonical(field, target["value"])
            if right:
                right_facts.add(key)
                if exact and supports_reference(quote, field, value, target["evidence"]):
                    reference_support += 1
            else:
                false_facts.append({"message_id": mid, "offer_id": scope, "field": field,
                                    "actual": value, "expected": target["value"] if target else None})

        right_alerts = set()
        correct_prior_source = 0
        wrong_alerts = []
        for actual in alerts:
            offer, field, mid = actual["offer_id"], actual["field"], actual["message_id"]
            key = offer, field, mid
            target = expected_transitions.get(key)
            if (target and canonical(field, actual["previous_value"]) == canonical(field, target["previous_value"])
                    and canonical(field, actual["new_value"]) == canonical(field, target["new_value"])
                    and key not in right_alerts):
                right_alerts.add(key)
                correct_prior_source += int(actual["previous_id"] in target["allowed_previous_ids"])
            else:
                wrong_alerts.append({"offer_id": offer, "field": field, "message_id": mid,
                                     "previous_id": actual["previous_id"],
                                     "old": actual["previous_value"], "new": actual["new_value"]})

        complete = len(cases) == len(baseline["cases"])
        retained = []
        if complete:
            for item in baseline["retained_observations"]:
                actual = latest.get((item["offer_id"], item["field"]))
                retained.append({**item, "actual_source_id": actual[0] if actual else None,
                                 "actual_value": actual[1] if actual else None,
                                 "match": bool(actual and actual[0] in item["acceptable_source_ids"] and
                                               canonical(item["field"], actual[1]) ==
                                               canonical(item["field"], item["value"]))})

        gaps = []
        for gap in baseline["unsupported_lifecycle_cases"]:
            if gap["message_id"] in ids:
                gaps.append({**gap, "implemented": gap["field"] in FIELDS,
                             "scored_as_supported": False,
                             "spurious_supported_alerts": [
                                 wrong for wrong in wrong_alerts if wrong["message_id"] == gap["message_id"]
                             ]})
        replay = scan(db, inbox, lambda _: (_ for _ in ()).throw(RuntimeError("Unexpected replay model call")))

    report = {
        "mode": mode,
        "case_coverage": f"{len(cases)}/{len(baseline['cases'])}",
        "oracle_not_semantic_accuracy": mode == "oracle",
        "states": dict(observed_states),
        "state_mismatches": wrong_states,
        "duplicate_cases_expected": sum(case["expected_state"] == "duplicate" for case in cases),
        "duplicate_cases_observed": observed_states["duplicate"],
        "fact_expected": len(expected_facts), "fact_observed": len(fact_rows),
        "fact_correct": len(right_facts), "fact_precision": ratio(len(right_facts), len(fact_rows)),
        "fact_recall": ratio(len(right_facts), len(expected_facts)),
        "fact_exact_citations": exact_quotes,
        "fact_reference_evidence_support": reference_support,
        "fact_extra_or_wrong": false_facts,
        "fact_missing": [
            {"message_id": mid, "field": field, "expected_value": expected_facts[(mid, field)]["value"]}
            for mid, field in sorted(set(expected_facts) - right_facts)
        ],
        "transition_expected": len(expected_transitions), "transition_observed": len(alerts),
        "transition_correct": len(right_alerts), "transition_precision": ratio(len(right_alerts), len(alerts)),
        "transition_recall": ratio(len(right_alerts), len(expected_transitions)),
        "transition_correct_prior_source": correct_prior_source,
        "transition_extra_or_wrong": wrong_alerts,
        "transition_missing": [
            dict(offer_id=scope, field=field, message_id=mid)
            for scope, field, mid in sorted(set(expected_transitions) - right_alerts)
        ],
        "retained_observations": retained,
        "retained_observation_correct": sum(item["match"] for item in retained),
        "retained_observation_expected": len(retained) if complete else None,
        "unsupported_lifecycle_cases": gaps,
        "replay_counts": replay,
    }
    write_json(run / "report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--oracle", action="store_true", help="Supply preauthored facts; test wiring only")
    modes.add_argument("--ollama", metavar="MODEL", help="Evaluate a local installed model")
    parser.add_argument("--port", type=int, default=11434)
    parser.add_argument("--limit", type=int, help="Evaluate first N chronological messages only")
    args = parser.parse_args()
    gold, _, oracle = load_fixture()
    if args.limit is not None and not 1 <= args.limit <= len(gold["cases"]):
        parser.error("--limit must be within the fixture size")
    if args.ollama and ("cloud" in args.ollama.casefold() or "/" in args.ollama or not 1 <= args.port <= 65535):
        parser.error("Select an installed local model and a valid loopback port")
    if args.oracle:
        mode, extractor = "oracle", lambda body: oracle[body]
    else:
        mode, extractor = f"ollama:{args.ollama}", OllamaExtractor(args.ollama, args.port)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    run = SNAPSHOTS / f"{stamp}-{uuid4().hex[:8]}"
    report = evaluate(extractor, mode, run, args.limit)
    print("Report:", run / "report.json")
    metric_prefixes = ("mode", "case_", "states", "fact_correct", "fact_expected", "fact_precision",
                       "fact_recall", "fact_exact", "fact_reference", "transition_correct",
                       "transition_expected", "transition_recall", "transition_precision",
                       "retained_observation_", "replay_counts")
    print(json.dumps({key: value for key, value in report.items()
                      if key.startswith(metric_prefixes)}, indent=2))


if __name__ == "__main__":
    main()
