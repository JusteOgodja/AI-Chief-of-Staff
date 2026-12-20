# Autonomous intake: eSIM supplier updates

The existing dashboard is unchanged. This optional worker processes new JSON messages in
a dedicated local inbox on its own, extracts claims via a configured model, and records
evidence and review items in SQLite. It does not send email, connect to a mailbox,
or update a catalog. Treat detected differences as candidates, not as established errors.
The offer identifier is provided by the intake adapter, not guessed by the model.

## Run with synthetic inputs

Install the existing backend requirements. By default the worker calls a local Ollama server. Start it with OLLAMA_NO_CLOUD=1 and the local qwen2.5-coder:3b model installed (or choose a local model with --model). For the optional hosted mode, add --provider openai --send-to-openai. Configure your own OPENAI_API_KEY as an
environment variable; never commit it or paste it into the UI. The explicit
--send-to-openai switch enables provider calls with the body of each input message.
Keep only approved data in the inbox. Provider usage can incur charges. The default model
can be overridden with --model.

```powershell
python -m agents.intake run --inbox examples/esim-inbox
python -m agents.intake reviews
python -m agents.intake status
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
evidence validation and failure handling. A live model test is separate. Exact quote
matching does not prove semantic support, so reviews always remain pending for a human.
Comparison is to the latest previously processed claim for the same offer and field;
it does not infer date precedence or choose the correct claim. No persistent service,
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
$env:AI_CHIEF_PUBLIC_REVIEW_DB = (Resolve-Path 'data/processed/intake.sqlite3').Path
python scripts/start-backend.py
```

The expanded evaluator reads a locally annotated manifest containing archive
message IDs, candidate groups, expected decisions, evidence excerpts and relative
paths to the raw public input files. It separates correct automatic detections,
misses, false automatic detections, tentative interpretations and exact source
quotes. Evidence overlap is a reproducible check, not a replacement for reviewing
whether the citation supports the claim.

```powershell
python -m scripts.evaluate_review_queue data/processed/apache-eval/expanded/manifest.json unseen-run
```
