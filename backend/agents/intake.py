"""Bounded autonomous intake; no mail sending, external actions or implicit provider."""
from __future__ import annotations

import argparse
import json
import sys
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


from backend.agents.review_pending import ReviewNeeded
from backend.agents.contracts import MAX_FILE_BYTES, FIELDS, Message, Fact, Extraction
from backend.providers.intake import OpenAIExtractor, OllamaExtractor, RELEASE_SYSTEM
from backend.storage.intake import connect, reviews
from backend.config.paths import DEFAULT_INTAKE_DB

def parse_facts(extractor, body: str, fields=FIELDS) -> list[Fact]:
    facts = Extraction.model_validate_json(extractor(body)).facts
    seen = set()
    for fact in facts:
        if (fact.field not in fields or fact.field in seen
                or not fact.value.strip() or not fact.quote.strip()
                or fact.quote not in body):
            raise ValueError("Unsupported field, duplicate field or invalid source quote")
        if fact.field == "release_vote" and fact.value not in {"opened", "approved", "cancelled", "rejected"}:
            raise ValueError("Unsupported release status")
        if fact.field == "release_vote" and not any(
            fact.quote in paragraph
            for paragraph in "\n".join(
                line if not line.lstrip().startswith(">") else ""
                for line in body.splitlines()
            ).split("\n\n")
        ):
            raise ValueError("The evidence must come from the current message")
        seen.add(fact.field)
    return facts


def _effective_iso(message: Message) -> str | None:
    if message.effective_at is None:
        return None
    return message.effective_at.astimezone(timezone.utc).isoformat()


def _review_anchor(body: str) -> str | None:
    from backend.agents.esim_guard import esim_authored_text
    _, authored = esim_authored_text(body)
    return next((line.strip() for line in authored.splitlines()
                 if 3 <= len(line.strip()) <= 500), None)


def process_file(conn, path: Path, extractor, fields=FIELDS, *,
                 require_verified_source: bool = False) -> str:
    # One consumer at a time, with atomic state and no silent fallback to heuristics.
    conn.execute("BEGIN IMMEDIATE")
    with conn:
        previous = conn.execute("SELECT state FROM intake WHERE filename=?", (path.name,)).fetchone()
        if previous:
            return previous[0]

        def record(state, detail=None):
            conn.execute("INSERT INTO intake VALUES (?, ?, ?)", (path.name, state, detail))
            return state

        try:
            if path.is_symlink():
                raise ValueError("Symbolic links are not accepted")
            with path.open("rb") as stream:
                raw = stream.read(MAX_FILE_BYTES + 1)
            if len(raw) > MAX_FILE_BYTES:
                raise ValueError("File is too large")
            message = Message.model_validate_json(raw)
        except (OSError, ValueError):
            return record("invalid", "Expected a bounded JSON message; submit a corrected file under a new name")

        existing = conn.execute("SELECT offer_id, body FROM messages WHERE message_id=?",
                                (message.message_id,)).fetchone()
        effective_at = _effective_iso(message)
        source_verified = (None if message.source_verified is None else int(message.source_verified))
        if existing:
            prior_meta = conn.execute("SELECT source_verified,effective_at FROM evidence_metadata WHERE message_id=?",
                                      (message.message_id,)).fetchone() or (None, None)
            if (existing == (message.offer_id, message.body)
                    and prior_meta == (source_verified, effective_at)):
                return record("duplicate")
            return record("invalid", "Message ID already exists with other content or attestation")

        unresolved = None
        try:
            if fields == FIELDS:
                # Fail closed for an explicit negative attestation, incomplete
                # verified source record, or any future-effective terms.
                if source_verified == 0 or (require_verified_source and source_verified != 1):
                    raise ReviewNeeded("Source not verified by intake adapter", quote=_review_anchor(message.body))
                if (require_verified_source or source_verified == 1) and effective_at is None:
                    raise ReviewNeeded("Effective timestamp missing", quote=_review_anchor(message.body))
                if effective_at is not None and message.effective_at > datetime.now(timezone.utc):
                    raise ReviewNeeded("Future-effective terms; verify when effective", quote=_review_anchor(message.body))
            facts = parse_facts(extractor, message.body, fields)
        except ReviewNeeded as pending:
            unresolved = pending
            # The eSIM guard may separately include a clearly confirmed clause.
            # Revalidate those observations exactly as in the normal path.
            try:
                facts = (parse_facts(lambda _: pending.accepted_facts_json, message.body, fields)
                         if pending.accepted_facts_json is not None else [])
            except ValueError:
                facts = []
        except Exception:
            # Keep provider errors out of the journal: they may contain the original text.
            return record("failed", "Model unavailable or invalid extraction; review before retrying")

        conn.execute("INSERT INTO messages VALUES (?, ?, ?)",
                     (message.message_id, message.offer_id, message.body))
        conn.execute("INSERT INTO evidence_metadata VALUES (?, ?, ?)",
                     (message.message_id, source_verified, effective_at))
        accepted_count = 0
        for fact in facts:
            previous_facts = conn.execute(
                "SELECT f.message_id, f.value, em.source_verified, em.effective_at "
                "FROM facts f JOIN messages m USING(message_id) "
                "LEFT JOIN evidence_metadata em USING(message_id) "
                "WHERE m.offer_id=? AND f.field=? ORDER BY f.rowid DESC LIMIT 1",
                (message.offer_id, fact.field),
            ).fetchone()
            if previous_facts and fields == FIELDS:
                previous_verified, previous_effective = previous_facts[2:]
                reason = None
                if previous_verified == 1 and source_verified != 1:
                    reason = "An unverified observation cannot supersede an attested source"
                elif require_verified_source and previous_verified != 1:
                    reason = "Verified mode cannot infer precedence over a legacy undated observation"
                elif previous_effective and not effective_at:
                    reason = "An undated observation cannot supersede a dated observation"
                elif previous_effective and effective_at:
                    old_date = datetime.fromisoformat(previous_effective)
                    new_date = datetime.fromisoformat(effective_at)
                    if new_date < old_date:
                        reason = "Older effective timestamp; preserved newer observation"
                    elif new_date == old_date and previous_facts[1].casefold().strip() != fact.value.casefold().strip():
                        reason = "Conflicting values at the same effective timestamp"
                if reason:
                    unresolved = unresolved or ReviewNeeded(reason, quote=fact.quote)
                    continue
            if previous_facts and previous_facts[1].casefold().strip() != fact.value.casefold().strip():
                conn.execute(
                    "INSERT INTO reviews (offer_id, field, previous_id, message_id) VALUES (?,?,?,?)",
                    (message.offer_id, fact.field, previous_facts[0], message.message_id),
                )
            conn.execute("INSERT INTO facts VALUES (?,?,?,?)",
                         (message.message_id, fact.field, fact.value, fact.quote))
            accepted_count += 1
        if unresolved is not None:
            conn.execute("INSERT INTO pending_interpretations VALUES (?,?,?,?,?)",
                         (message.message_id, message.offer_id, unresolved.reason,
                          unresolved.proposed_status, unresolved.quote))
            return record("pending_review", unresolved.reason)
        return record("processed" if accepted_count else "no_claims")


def scan(conn, inbox: Path, extractor, limit=20, fields=FIELDS, *,
         require_verified_source: bool = False) -> dict[str, int]:
    counts: dict[str, int] = {}
    for path in sorted(inbox.glob("*.json")):
        if conn.execute("SELECT 1 FROM intake WHERE filename=?", (path.name,)).fetchone():
            continue
        state = process_file(conn, path, extractor, fields, require_verified_source=require_verified_source)
        counts[state] = counts.get(state, 0) + 1
        if sum(counts.values()) >= limit:
            break
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_INTAKE_DB)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("--inbox", type=Path, required=True)
    run.add_argument("--provider", choices=["ollama", "openai"], default="ollama")
    run.add_argument("--port", type=int, default=11434)
    run.add_argument("--profile", choices=["esim", "release-vote"], default="esim")
    run.add_argument("--send-to-openai", action="store_true",
                     help="Confirm this dedicated inbox is approved for sending to OpenAI")
    run.add_argument("--model")
    run.add_argument("--require-verified-source", action="store_true",
                     help="Require trusted-adapter source attestation and effective timestamp for eSIM observations")
    run.add_argument("--watch", action="store_true")
    run.add_argument("--interval", type=int, default=30)
    commands.add_parser("reviews")
    commands.add_parser("status")
    args = parser.parse_args()
    if args.command == "run":
        if args.require_verified_source and args.profile != "esim":
            parser.error("Source attestation mode is only implemented for eSIM")
        if not args.inbox.is_dir() or args.interval < 10:
            parser.error("Use an existing dedicated inbox and an interval of at least 10 seconds")
        if args.provider == "openai":
            if args.profile != "esim":
                parser.error("The release-vote profile runs only with the local model")
            if not args.send_to_openai:
                parser.error("Use --send-to-openai only for an inbox approved for external processing")
            try:
                from backend.agents.esim_guard import EsimGuardedExtractor
                extractor = EsimGuardedExtractor(OpenAIExtractor(args.model or "gpt-4o-mini"))
            except Exception:
                parser.error("OpenAI configuration unavailable; set OPENAI_API_KEY in your environment")
        else:
            if args.send_to_openai or not 1 <= args.port <= 65535:
                parser.error("Use a valid loopback port without --send-to-openai for Ollama")
            model = args.model or "qwen2.5-coder:3b"
            if "cloud" in model.casefold() or "/" in model:
                parser.error("Select a locally installed model with remote features disabled")
            if args.profile == "release-vote":
                from backend.agents.release_votes import ReleaseVoteExtractor
                extractor = ReleaseVoteExtractor(OllamaExtractor(model, args.port, RELEASE_SYSTEM))
            else:
                from backend.agents.esim_guard import EsimGuardedExtractor
                extractor = EsimGuardedExtractor(OllamaExtractor(model, args.port))
    with closing(connect(args.db)) as conn:
        if args.command == "reviews":
            print(json.dumps(reviews(conn), indent=2))
        elif args.command == "status":
            print(json.dumps([dict(zip(("file", "state", "detail"), row)) for row in conn.execute(
                "SELECT filename, state, detail FROM intake ORDER BY rowid")], indent=2))
        else:
            try:
                while True:
                    counts = scan(conn, args.inbox, extractor,
                                  fields=("release_vote",) if args.profile == "release-vote" else FIELDS,
                                  require_verified_source=args.require_verified_source)
                    if counts or not args.watch:
                        print(json.dumps(counts), flush=True)
                    if not args.watch:
                        return 1 if counts.get("failed") or counts.get("invalid") else 0
                    time.sleep(args.interval)
            except KeyboardInterrupt:
                return 0


if __name__ == "__main__":
    sys.exit(main())
