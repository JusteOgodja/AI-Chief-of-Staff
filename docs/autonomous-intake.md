# Autonomous intake: eSIM supplier updates

The existing dashboard is unchanged. This optional worker processes new JSON messages in
a dedicated local inbox on its own, extracts claims via a configured model, and records
evidence and review items in SQLite. It does not send email, connect to a mailbox,
or update a catalog. Treat detected differences as candidates, not as established errors.
The offer identifier is provided by the intake adapter, not guessed by the model.

## Run with synthetic inputs

Install the backend requirements from the repository root. By default the worker calls a local Ollama server. Start it with the OLLAMA_NO_CLOUD environment variable set to 1 and the local qwen2.5-coder:3b model installed (or choose a local model with --model). For the optional hosted mode, first install `requirements-openai.txt`, then add --provider openai --send-to-openai. Configure your own OPENAI_API_KEY as an
environment variable; never commit it or paste it into the UI. The explicit
--send-to-openai switch enables provider calls with the body of each input message.
Keep only approved data in the inbox. Provider usage can incur charges. The default model
can be overridden with --model.

```powershell
python -m backend.agents.intake run --inbox examples/esim-inbox
python -m backend.agents.intake reviews
python -m backend.agents.intake status
```

With the sample data the expected review is 10 GB versus 5 GB, with quotes and source IDs.
Use --watch to keep the worker running, with a 30-second poll by default; stop with Ctrl+C.
In watch mode use a dedicated directory and write incoming files to a temporary name
before renaming to .json. Files should be immutable; after reviewing a failed job, use a
new filename for controlled retry. The same message ID and content do not create duplicates.
One pass processes up to 20 previously unhandled files; files are taken in lexical order.
Use --db before the subcommand to select a different local database. Keep it private:
it contains source text and quotes.

## Limits and testing

Automated tests substitute model outputs to exercise ingestion, restart, isolation,
evidence validation and failure handling. A live model test is separate. An exact quote alone does not prove semantic support. The eSIM guard additionally checks
field cues, units, polarity, the target of a correction and conflicting values, and
can abstain rather than invent a fact. Detected changes and pending interpretations are
review items, not an external action or definitive judgment. No persistent service,
authentication, or real mailbox is configured by default.

## Dashboard review queue

When a formal public release message has an unfamiliar formulation, the worker tries
a local model. It stores a proposed status only if there is an exact quote in the
authored message that can be shown to a reviewer. Quoted prior messages do not count
as evidence. With no usable model response, an item still appears without a suggestion.
A proposal is never written to the official claims table. A personal ballot is not
treated as a release decision.

Use a dedicated database containing only public or synthetic evaluation material.
After running intake, set `AI_CHIEF_PUBLIC_REVIEW_DB` to the database's absolute
path in the terminal used to launch the local backend. Open **Needs review** in the
dashboard. The read-only API returns source message IDs and bounded citations, never
whole email bodies, and the dashboard does not offer write or send actions.
The route is disabled unless this variable is set. Keep the server bound to localhost;
it is not an authenticated review service for real email or personal records.

```powershell
$env:AI_CHIEF_PUBLIC_REVIEW_DB = (Resolve-Path 'runtime/processed/intake.sqlite3').Path
python scripts/start-backend.py
```

The expanded evaluator reads a locally annotated manifest containing archive
message IDs, candidate groups, expected decisions, evidence excerpts and relative
paths to the raw public input files. It separates correct automatic detections,
misses, false automatic detections, tentative interpretations and exact source
quotes. Evidence overlap is a reproducible check, not a replacement for reviewing
whether the citation supports the claim.

```powershell
python -m scripts.evaluate_review_queue runtime/processed/apache-eval/expanded/manifest.json unseen-run
```

## eSIM intake: provisional terms

The default eSIM worker now screens authored passages before model extraction.
Draft, temporary or lifecycle passages are sent to the read-only review queue
rather than stored as current terms. A distinct confirmed clause in a mixed
message can still contribute a normal observation, while the provisional clause
is retained only as pending evidence. Quoted prior messages, historical wording
and explicitly rejected alternatives cannot provide an accepted update.

The guard verifies that an accepted quantity is supported by an exact authored
passage and normalizes equivalent amounts before calculating changes. A currency
symbol with no unambiguous currency is not enough to establish a price. These
rules intentionally abstain on unsupported phrasing. A trusted intake adapter must
attest the source and effective date for authoritative observations; the worker itself
does not authenticate senders or establish their commercial authority. Withdrawals/cancellations may be queued
for review but are not implemented as an authoritative offer-status field.
Use this only for the local synthetic/public test workflow; no mailbox,
catalog writes or external messages are configured.


## Source and date policy

The optional strict mode requires explicit source attestation and an effective date
with a timezone (for example, `"source_verified": true` and
`"effective_at": "2026-12-01T10:00:00Z"`). These values are supplied by an
authorized intake adapter, not taken from message text or inferred by the model.
The local JSON examples are **fictional**; setting the flag manually does not
authenticate a real email. A genuine adapter and source authority policy would
be prerequisites for operational use.

```powershell
python -m backend.agents.intake --db runtime/processed/strict-intake.sqlite3 run --inbox <approved-inbox> --require-verified-source --watch
python -m backend.agents.intake --db runtime/processed/strict-intake.sqlite3 status
python -m backend.agents.intake --db runtime/processed/strict-intake.sqlite3 reviews
```

Explicitly unverified messages, missing required timestamps, future-effective
terms, stale dates and conflicting equal-date updates are queued instead of
overwriting prior observations. An unverified observation cannot supersede an
attested one; an undated one cannot supersede a dated one. Legacy messages without
metadata remain eligible for synthetic observation-only testing, not proven
authoritative facts. Replay of unchanged message identity, body and metadata
does not mutate the store. Same identity with different content or metadata is
not silently accepted. Review items can contain an exact bounded source quote.
The `reviews` CLI reports detected changes; the separate **Needs review** API/UI
reports provisional or uncertain interpretations, not an approval workflow.

For regression and held-out evaluation:

```powershell
python -m scripts.evaluate_esim_review_holdout --oracle
python -m scripts.evaluate_esim_review_holdout --ollama qwen2.5-coder:3b
python -m scripts.evaluate_esim_review_holdout --fixture benchmarks/esim-validation-v2 --check-fixture
python -m scripts.evaluate_esim_review_holdout --fixture benchmarks/esim-validation-v2 --ollama qwen2.5-coder:3b
```

Oracle mode checks the ingestion and scoring plumbing using gold-supplied model
outputs, not model performance. The distinct v2 fixture is synthetic and frozen
before guard tuning; see its README for provenance. The test suite does not
establish universal accuracy, secure multi-user deployment, authenticated sender
identity, or the ability to resolve and write external commercial decisions.
