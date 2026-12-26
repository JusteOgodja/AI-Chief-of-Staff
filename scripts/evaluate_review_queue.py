"""Evaluate automatic decisions and the review queue against a labeled local manifest."""
import argparse
import json
import re
from contextlib import closing
from pathlib import Path

from backend.providers.intake import RELEASE_SYSTEM, OllamaExtractor
from backend.storage.intake import connect
from backend.agents.intake import scan
from backend.agents.release_votes import ReleaseVoteExtractor, authored_text


def normal(text):
    return " ".join(str(text).casefold().split())


def in_annotation(quote, evidence):
    if not quote:
        return False
    got = normal(quote)
    for excerpt in evidence:
        gold = normal(excerpt)
        if min(len(gold), len(got)) >= 16 and (got in gold or gold in got):
            return True
    return False


def run(manifest: Path, name: str, port: int, without_model: bool = False):
    root = manifest.resolve().parent
    cases = json.loads(manifest.read_text(encoding="utf-8-sig"))["cases"]
    keys = [case["source_id"] for case in cases]
    if not keys or len(set(keys)) != len(keys):
        raise ValueError("Cases need unique archive message IDs")
    work = root / name
    inbox = work / "inbox"
    inbox.mkdir(parents=True)
    db_path = work / "run.sqlite3"
    def unavailable(_):
        raise RuntimeError("Model disabled for the fallback resilience pass")

    model = unavailable if without_model else OllamaExtractor("qwen2.5-coder:3b", port, RELEASE_SYSTEM)
    extractor = ReleaseVoteExtractor(model)
    results = []
    with closing(connect(db_path)) as db:
        for idx, case in enumerate(cases):
            source_id = case["source_id"]
            source_path = (root / case["raw_path"]).resolve()
            if not source_path.is_relative_to(root):
                raise ValueError("An archive path escaped the evaluation folder")
            archived = json.loads(source_path.read_text(encoding="utf-8-sig"))
            mid_matches = [email for email in archived["emails"] if email.get("mid") == source_id]
            if len(mid_matches) != 1 or not mid_matches[0].get("body"):
                raise ValueError(f"Could not uniquely load archive body: {source_id}")
            source = mid_matches[0]
            clean = re.sub(r"[-.\w]+@[-.\w]+", "[email]", source["body"])
            text = f"Subject: {source['subject']}\n\n{clean[:7000]}"
            qualified = {"message_id": source_id, "offer_id": case["candidate"], "body": text}
            (inbox / f"{idx:03d}.json").write_text(json.dumps(qualified), encoding="utf-8")
            outcome = scan(db, inbox, extractor, fields=("release_vote",))
            row = db.execute("SELECT value, quote FROM facts WHERE message_id=?", (source_id,)).fetchone()
            proposal = db.execute("SELECT proposed_status, quote FROM pending_interpretations WHERE message_id=?",
                                  (source_id,)).fetchone()
            expected = case["expected"]
            auto, auto_quote = row or (None, None)
            suggested, suggested_quote = proposal or (None, None)
            quote = auto_quote or suggested_quote
            evidence = case.get("evidence") or []
            posted = {
                "source_id": source_id, "expected": expected, "automatic": auto,
                "queued": proposal is not None, "suggestion": suggested, "outcome": outcome,
                "strategy": extractor.strategy, "exact_authored_quote": bool(quote and quote in authored_text(text)[1]),
                "overlaps_labeled_evidence": in_annotation(quote, evidence),
            }
            results.append(posted)
            print(json.dumps(posted), flush=True)
        replay = scan(db, inbox, extractor, fields=("release_vote",))
    positives = [r for r in results if r["expected"] is not None]
    negatives = [r for r in results if r["expected"] is None]
    report = {
        "model_enabled": not without_model,
        "cases": len(results), "expected_decisions": len(positives), "expected_non_decisions": len(negatives),
        "automatic_correct": sum(r["automatic"] == r["expected"] for r in positives),
        "automatic_wrong_status": sum(r["automatic"] not in (None, r["expected"]) for r in positives),
        "decisions_in_review": sum(r["queued"] for r in positives),
        "correct_suggestions_in_review": sum(r["queued"] and r["suggestion"] == r["expected"] for r in positives),
        "missed_without_review": sum(not r["queued"] and r["automatic"] is None for r in positives),
        "false_automatic_decisions": sum(r["automatic"] is not None for r in negatives),
        "non_decisions_in_review": sum(r["queued"] for r in negatives),
        "automatic_exact_quotes": sum(r["automatic"] is not None and r["exact_authored_quote"] for r in results),
        "automatic_citations_matching_labeled_excerpt": sum(
            r["automatic"] is not None and r["overlaps_labeled_evidence"] for r in results),
        "review_exact_quotes": sum(r["queued"] and r["exact_authored_quote"] for r in results),
        "replay": replay,
        "cases_detail": results,
    }
    (work / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "cases_detail"}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("run_id")
    parser.add_argument("--port", type=int, default=11434)
    parser.add_argument("--without-model", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[\w-]+", args.run_id):
        parser.error("Use a simple run folder name")
    run(args.manifest, args.run_id, args.port, args.without_model)
