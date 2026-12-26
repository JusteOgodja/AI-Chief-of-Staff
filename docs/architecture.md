# Architecture

The codebase has two local workflows. The dashboard explores a graph and truth
snapshot; the autonomous worker processes files and queues uncertain
interpretations. Neither is authenticated for real multi-user deployment.

```mermaid
flowchart LR
  User[Local operator] --> UI[React frontend]
  UI --> API[FastAPI routes and contracts]
  API --> Orch[Query orchestrator]
  Orch --> Agents[Memory / coordinator / critic]
  Agents --> Graph[(Graph and truth snapshots)]
  Demo[Synthetic examples] --> Graph
  Pipeline[Ingest / enrich / build / populate] --> Graph
  Inbox[Approved local JSON directory] --> Intake[Bounded polling worker]
  Intake --> Guard[Semantic / source / date checks]
  Guard --> Provider[Explicit local or approved hosted extraction]
  Provider --> Guard
  Intake --> DB[(Private SQLite journal)]
  DB --> Review[Read-only review projection]
  Review --> API
  Bench[Separate frozen fixtures + evaluator] --> Intake
```

## Separation of responsibilities

- `backend/agents/` owns orchestration, observation rules, abstention and
  chronology. Model suggestions are untrusted input, never permission to act.
- `backend/providers/` contains model transport. Optional dashboard enrichment
  is separate from the guarded autonomous intake (the latter does not silently
  fall back after provider failure).
- `backend/storage/` initializes SQLite and projects reviews; the intake worker
  owns the transaction that coordinates state and validation.
- `backend/api/` defines Pydantic HTTP contracts and routes. The review API opens
  its configured database read-only and exposes bounded citations, not full mail.
- `backend/config/` keeps repository paths explicit and local endpoints bound to
  loopback. The backend can use a complete generated dashboard snapshot pair or
  the supplied synthetic demo. A partial pair is not mixed with demo data.
- `frontend/` reads API data; the demo is served from the backend, not from
  fabricated frontend responses.

The optional continuous local worker processes only a caller-specified inbox;
the repository adds no persistent service or external publication capability.
See the [intake guide](autonomous-intake.md) and [validation report](esim-guarded-validation.md).
