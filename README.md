# AI Chief of Staff

An applied-AI prototype for exploring how decisions and information move through a team. A FastAPI backend exposes a directed communication graph, a record of extracted facts and decisions, and query routes for changes, stakeholders and possible conflicts. A React interface consumes those endpoints.

This is a hackathon prototype, not an autonomous assistant: the query router uses intent keywords and graph analysis, and it does not send messages or take actions. Conflict flags and stakeholder suggestions are prompts for human review, not definitive judgments.

## Run locally

Prerequisites: Git, Python 3.11 and Node.js 22 with npm. The included dataset is synthetic. The main application runs without an API key, Ollama or a real mailbox.

**Backend** (PowerShell, from the repository root):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/start-backend.py
```

On macOS/Linux, use `.venv/bin/python` instead. The API listens on `http://127.0.0.1:8000`; OpenAPI docs are at `/docs` on that server.

**Frontend** (another terminal, from the repository root):

```sh
cd frontend_modern
npm ci
npm run dev
```

Open `http://localhost:8080`. The Vite development server forwards API calls to the local backend. For a separately hosted frontend, use a same-origin reverse proxy for `/api`, or set `VITE_API_BASE_URL` at build time and configure allowed origins at the backend.

Try **Knowledge Graph** to see people and topics connected by live API data, or enter **What changed today?** in the agent interface. The supplied sample is historical, so a recent-change query may correctly return no results. **What is the current truth?** accesses the stored baseline.

## Repository layout

| Path | Purpose |
| --- | --- |
| `api/` | FastAPI routes and data contracts |
| `agents/` | Keyword-based routing, memory, coordination and conflict analysis |
| `graph/`, `truth/` | Graph and decision stores |
| `ingestion/`, `extraction/` | Ingestion, synthetic-data generator and optional LLM enrichment |
| `data/` | Small synthetic input and precomputed graph/truth snapshots |
| `frontend_modern/` | React, TypeScript and Vite UI |
| `scripts/`, `tests/` | Local startup and regression tests |

## Verification

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
cd frontend_modern
npm run typecheck
npm run lint
npm test
npm run build
```

To test HTTP directly: `curl http://127.0.0.1:8000/api/health`. The API tests exercise health, queries, conflict and overload outputs, validation, edge serialization and graph connections.

Do not commit a real `.env`, Python environments, caches, or organizational messages. `.env.example` documents optional extraction configuration; keep real provider credentials only in your local environment. Optional live extraction and production deployment are outside the baseline tests. No license is implied for third-party datasets.

## Optional autonomous intake

Process new supplier messages without a prompt and surface evidence-backed review items. See [autonomous intake](docs/autonomous-intake.md).
