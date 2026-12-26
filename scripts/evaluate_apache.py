"""Replay the development set and an independent public Apache evaluation set offline."""
import argparse
import json
import re
from contextlib import closing
from pathlib import Path

from backend.providers.intake import RELEASE_SYSTEM, OllamaExtractor
from backend.storage.intake import connect, reviews
from backend.agents.intake import scan
from backend.agents.release_votes import ReleaseVoteExtractor

DEV = [
    ("superset", "superset-7.0.0rc1", "opened"),
    ("q81dk30hv4psr0jmld444qytx95trnbv", "superset-7.0.0rc1", None),
    ("wxlqkx64bx77s97q6rtpxlcxzm2xm28q", "superset-7.0.0rc1", None),
    ("polaris-open", "polaris-1.9.0rc0", "opened"),
    ("ojhmmqc6wg86wcn95r8mlqtsy1szcqw6", "polaris-1.9.0rc0", None),
    ("y5qs9omxb6cv368nsxvvnpvd7t9nyo74", "polaris-1.9.0rc0", "cancelled"),
    ("4pdw79ckcqf3ttyvzhotot28w1yjohb4", "polaris-1.9.0rc1", "approved"),
]
HOLDOUT = [
    ("xzky1vsg0v2s3wlnmzoh1dqvbj69177f", "airflow-3.3.0rc2", "opened"),
    ("vkxk6c22okfmbf4kpol8kqvwshswfd31", "airflow-3.3.0rc2", None),
    ("gvxzo0w9gh79xlo2vzmr6qdrq5lzoklr", "airflow-3.3.0rc2", None),
    ("d1bs8o1r98xwwcornpnfj62dntzg4gwn", "airflow-3.3.0rc2", "approved"),
    ("wwqb932r6wfk95tndqm5ytkh2z6xz5y3", "karaf-4.4.12rc0", "cancelled"),
    ("8km0gzsxssrcob8gb9llktmnnrntsr9q", "netbeans-32", "approved"),
    ("sq5djdm5ttbscbtdw5ykp5vl4dfb8p56", "zookeeper-3.9.4rc0", "opened"),
]
FIELDS = ("release_vote",)


def evaluate(base: Path, work: Path, holdout: bool, port: int):
    work.mkdir(parents=True)
    inbox = work / "inbox"
    inbox.mkdir()
    model = ReleaseVoteExtractor(OllamaExtractor("qwen2.5-coder:3b", port, RELEASE_SYSTEM))
    labels = HOLDOUT if holdout else DEV
    labels_dir = base / "holdout" if holdout else base
    matches = 0
    results = []
    with closing(connect(work / "run.sqlite3")) as db:
        for index, (name, scope, expected) in enumerate(labels):
            source = json.loads((labels_dir / f"{name}.json").read_text(encoding="utf-8"))["emails"][0]
            mid = source["mid"]
            clean_body = re.sub(r"[-.\w]+@[-.\w]+", "[email]", source["body"])
            body = f"Subject: {source['subject']}\n\n{clean_body[:4100]}"
            (inbox / f"{index:02}.json").write_text(
                json.dumps({"message_id": mid, "offer_id": scope, "body": body}), encoding="utf-8"
            )
            state = scan(db, inbox, model, fields=FIELDS)
            fact = db.execute("SELECT value,quote FROM facts WHERE message_id=?", (mid,)).fetchone()
            actual = fact[0] if fact else None
            match = actual == expected and bool(state.get("processed") or state.get("no_claims"))
            matches += int(match)
            result = {"source_id": mid, "expected": expected, "actual": actual,
                      "state": state, "strategy": model.strategy, "match": match}
            print(json.dumps(result), flush=True)
            results.append(result)
        alerts = [{key: row[key] for key in ("status", "previous_id", "message_id", "previous_value", "new_value")}
                  for row in reviews(db)]
        report = {"correct": matches, "total": len(labels), "results": results, "alerts": alerts,
                  "replay": scan(db, inbox, model, fields=FIELDS)}
        print(json.dumps(report), flush=True)
        (work / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_dir", type=Path)
    parser.add_argument("run_id")
    parser.add_argument("--port", type=int, default=11434)
    parser.add_argument("--holdout", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[\w-]+", args.run_id):
        parser.error("Use a simple run folder name")
    evaluate(args.archive_dir, args.archive_dir / args.run_id, args.holdout, args.port)


if __name__ == "__main__":
    main()
