# AI Chief of Staff

A local organizational-intelligence prototype with two complementary workflows:
a dashboard for exploring a communication graph and an optional bounded
autonomous intake worker for processing approved message files without a
per-message prompt. The worker records exact evidence, checks semantics and source
chronology, and explicitly queues uncertainty or records failed jobs.

The application ships with **synthetic demonstration data**. It does not connect
to a live mailbox or modify an external catalog. It is not a production-ready,
authenticated decision-making service. The [guarded validation report](docs/esim-guarded-validation.md)
states the measured precision, recall and limitations of the local model.

## Quick start

Requirements: Git, Python 3.11, Node.js 22, npm. The ordinary dashboard requires
neither an API key nor an AI model. All commands below are run from the repository
root unless marked otherwise.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts/start-backend.py
```

**macOS/Linux**

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/start-backend.py
```

In a second terminal:

```sh
cd frontend
npm ci --ignore-scripts
npm run dev
```

Open `http://localhost:8080`. The backend listens only on
`http://127.0.0.1:8000`; the interactive API specification is at
`http://127.0.0.1:8000/docs`. Vite forwards relative /api requests.
The dashboard reads the packaged synthetic graph and truth snapshots by default.
A failed or unavailable API request is not replaced with fictional results.

Try **Knowledge Graph** to inspect the actual demo relationships, or ask
**What changed today?** in the agent interface. The sample is historical: a
recent-change query can correctly return no results.
**What is the current truth?** reads the stored demo baseline.

## Public synthetic demonstration

**[Open the hosted demonstration](https://ai-chief-of-staff-gamma.vercel.app/).**

The separate [public demo configuration](docs/public-demo.md) supports a
bounded, read-only web deployment: rule-based query routing, a fixed fictional
graph, and a live execution of the actual intake guard using frozen reference
extractor outputs. It never reads local/runtime data. The optional hosted
experiment sends only three fixed fictional samples to Groq GPT-OSS 20B when
configured by the operator, and explicitly falls back to reference replay when
unavailable. The published evidence separates actual hosted sample results,
artificial replay and recorded local-model evaluation.

## Autonomous local intake

Install Ollama separately only if you need local extraction. Use a locally
installed model and disable Ollama cloud features (OLLAMA_NO_CLOUD=1). The
benchmark model was qwen2.5-coder:3b. The folder worker can run a single pass or
watch for newly arriving immutable JSON messages:

```sh
python -m backend.agents.intake --db runtime/processed/intake.sqlite3 run --inbox examples/esim-inbox
python -m backend.agents.intake --db runtime/processed/intake.sqlite3 status
python -m backend.agents.intake --db runtime/processed/intake.sqlite3 reviews
```

Add `--watch` to run continuously. Add `--require-verified-source` when a trusted
adapter supplies actual source attestation and effective timestamps; the model
does not authenticate messages. Do not connect a real inbox or share private
records with the unauthenticated app. The optional hosted extractor requires
`pip install -r requirements-openai.txt`, the user's own key and explicit
approval of the input; it is not necessary for the local workflow.

For the review queue and exact schema, see [autonomous intake](docs/autonomous-intake.md).

## Repository layout

| Path | Responsibility |
| --- | --- |
| `backend/agents/` | Query routing, business logic, guarded intake orchestration and source/review decisions |
| `backend/providers/` | Local/optional hosted model transport, separated from intake decisions |
| `backend/storage/` | SQLite schema, connections and read-only review projections |
| `backend/api/` | FastAPI routes and transport contracts |
| `backend/config/` | Repository-relative paths and local API settings |
| `backend/ingestion/`, `backend/extraction/`, `backend/graph/`, `backend/truth/` | Historical dashboard data pipeline and graph/truth domain |
| `frontend/` | React, TypeScript, Vite, styles and UI tests |
| `examples/` | Synthetic dashboard/source snapshots and small intake demonstration |
| `benchmarks/` | Frozen fictional evaluation inputs and gold labels, not production data |
| `scripts/`, `tests/` | Entry point, evaluation runners and Python regression tests |
| `runtime/` | Ignored local data, databases and reports; created as needed |
| `docs/`, `.github/` | Architecture, evaluation evidence, instructions and CI |

See [architecture and data flow](docs/architecture.md) and
[data provenance & migration](docs/data-and-migration.md).

## Verification

```sh
python -m pip install -r requirements-dev.txt
python -m pip check
python -m compileall -q backend scripts tests
python -m pytest -q
python -m scripts.evaluate_esim_review_holdout --check-fixture
python -m scripts.evaluate_esim_review_holdout --fixture benchmarks/esim-validation-v2 --check-fixture
python -m scripts.evaluate_esim_review_holdout --oracle
cd frontend
npm run typecheck
npm run lint
npm test
npm run build
```

The oracle uses gold-supplied model responses to verify ingestion/scoring
plumbing; it is not AI performance. [Recorded actual local model results](docs/esim-guarded-validation.md)
are distinct from software regression tests. Python 3.11 core/test dependencies are pinned through the verified
constraints file (platform-specific wheels are selected on install); optional
hosted-only extras resolve separately. The npm lockfile fixes frontend resolution.
CI runs checks on Ubuntu. No repository-wide license is currently declared; no license is implied
for third-party datasets. Never commit credentials, actual email records, or
generated runtime databases.
