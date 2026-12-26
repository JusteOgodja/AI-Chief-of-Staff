# Data provenance, paths and migration

## Data boundaries

- `examples/dashboard/emails.csv`: synthetic hackathon-era communication
  sample; `graph.json` and `truth.json` are the precomputed, synthetic local
  dashboard snapshots. Their original bytes are retained.
- `examples/esim-inbox/`: two fictional supplier messages for the local worker.
- `benchmarks/esim-benchmark/`: early fictional eSIM evaluation with manual
  gold labels; `benchmarks/esim-review-holdout/`: former holdout, now regression;
  `benchmarks/esim-validation-v2/`: distinct frozen synthetic test. All original
  fixture input/label bytes are kept. Existing SHA-256 manifests remain valid.
- `runtime/`: ignored local workspace for ingestion outputs, SQLite journals,
  generated graph/truth, benchmark JSON reports and optional approved raw files.
  It can hold sensitive information. Do not make it public.

The Apache evaluator can use separate authorized public archives obtained by
the operator. The repository contains no harvested archive or actual mailbox.
Keep public-data acquisition and its permissions separate from synthetic tests.

## Historical dashboard pipeline

The shipped graph/truth pair remains unchanged. To regenerate a fresh
synthetic dashboard in the ignored runtime folder:

```sh
python -m backend.ingestion.run_ingestion
python -m backend.extraction.run_enrich
python -m backend.graph.run_build
python -m backend.truth.populate_truth
```

With no `.env`, enrichment uses heuristics. Running the optional mock-data
generator writes a *new* random sample to `runtime/raw/emails.csv`; use
`python -m backend.ingestion.run_ingestion --input runtime/raw/emails.csv`
to ingest that instead. The generated pair is used on the next backend start
when both graph and truth are present. The two optional environment variables
AI_CHIEF_GRAPH_PATH and AI_CHIEF_TRUTH_PATH allow explicitly selecting another
complete pair. Do not mix data from different sources.

## Migration from the previous repository layout

| Previous | Now |
| --- | --- |
| `python scripts/start-backend.py` | unchanged |
| `python -m agents.intake` | `python -m backend.agents.intake` |
| `python -m ingestion.*`, `extraction.*`, `graph.*`, `truth.*` | prefix module with `backend.` |
| `frontend_modern/` | `frontend/` (same npm scripts/port) |
| `data/raw/emails.csv`, `data/processed/graph.json`, `truth.json` | `examples/dashboard/` immutable synthetic inputs |
| `data/processed/intake.sqlite3` | `runtime/processed/intake.sqlite3` |
| `examples/esim-benchmark`, `esim-review-holdout`, `esim-validation-v2` | `benchmarks/` (same fixture names) |
| `data/processed/<benchmark>/<run>` | `runtime/benchmarks/<benchmark>/<run>` |

The existing `python -m scripts.evaluate_*` commands are unchanged; explicit
`--fixture` paths now point to `benchmarks/`. Existing local journals are not
automatically moved or overwritten: keep a private copy or point `--db` at
the original file if desired. The public-review environment variable still
accepts an absolute local database path.

Check frozen integrity with:

```sh
python -m scripts.evaluate_esim_review_holdout --check-fixture
python -m scripts.evaluate_esim_review_holdout --fixture benchmarks/esim-validation-v2 --check-fixture
```

Historical recorded scores remain from the original model runs. The layout
refactor does not rerun or retrain the model, change gold labels, or change
validation thresholds.


## Layout-refactor regression verification

The layout migration was verified using a newly created Python 3.11 environment
and a clean npm install from their official package registries. Core/test
Python dependencies resolve to 29 installed packages and pass dependency
consistency checks. The former unused dashboard/data-stack packages are no
longer required. The optional hosted OpenAI transport was not called.

- All 40 original Python tests and 3 additional migration/regression tests pass.
- All 9 original frontend tests and 2 new dashboard evidence tests pass; typecheck,
  lint and production build pass. The large-bundle optimization warning remains.
- The existing 12-message oracle result is unchanged (12 correct states/facts,
  5 transitions, 4 pending reviews, 6 retained checkpoints, no replay mutations).
  The independent v2 frozen SHA-256 inputs match. No live LLM benchmark was rerun.
- The documented backend and frontend startup commands served HTTP 200 and
  the frontend's /api proxy returned matching backend health data. The historical
  synthetic ingestion/enrichment/build/populate commands ran without an AI model.

These observations are checks of application structure and software behavior,
not new evidence about model accuracy or production autonomy.
