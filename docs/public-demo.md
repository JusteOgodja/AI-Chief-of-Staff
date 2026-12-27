# Public synthetic demonstration

The local workflow and its optional autonomous folder worker remain separate
from the public deployment. The public application:

- Uses the committed fictional graph and truth snapshots, never local runtime
  files, custom data paths or the optional local review database.
- Executes the existing analytical agents with rule-based query routing and
  exposes only their bounded read-only API. No external writes, mailboxes,
  AI-provider calls or model keys are enabled. Query text is not persisted by
  the app; visitors should not enter private information.
- Runs the real guarded intake and SQLite deduplication on the 18 committed
  fictional v2 files at startup using a **gold-supplied artificial extractor**.
  It uses an in-memory database and exposes the computed read-only review
  queue and counts. This replay is plumbing evidence, not live model accuracy.
  The distinct [recorded local-model evaluation](esim-guarded-validation.md)
  includes measured precision, recall and limitations.
- Serves the built React frontend and API from one HTTPS origin. The container
  runs as a non-root user, accepts bounded query bodies, disables API docs and
  uses an explicit route list. It does not expose source files or private paths.

## Run the public mode locally

Build with Node 22 and Python 3.11. From the repository root:

```sh
python -m pip install -r requirements.txt
cd frontend
npm ci --ignore-scripts
VITE_PUBLIC_DEMO=true npm run build
cd ..
PORT=10000 python -m backend.api.public_demo
```

Open http://127.0.0.1:10000. The hosted entry point binds to 0.0.0.0, so use
only the included public synthetic application for this command. Continue
using the existing loopback launcher for the local workspace.

A reproducible multi-stage build is provided as `Dockerfile`:

```sh
docker build -t ai-chief-demo .
docker run --rm -p 127.0.0.1:10000:10000 ai-chief-demo
```

## Vercel Hobby deployment

Import the public repository with its root directory (not `frontend/`) and
the FastAPI framework preset. The tracked `app.py` exports only the isolated
synthetic ASGI application. `.python-version` selects Python 3.12 (the
runtime dependencies and tests also work with 3.11 for the local/Docker
workspace). The tracked `vercel.json` creates the public React build and
bundles only the required fixtures, entry-point support and static artifacts.
No model credentials, databases, persistent disks or environment keys
are required. Keep the personal, non-commercial demonstration on Hobby.

The public API runs as an on-demand function; it does not host an always-on
intake process. Middleware remains active for the bundled static assets.
The GitHub workflow verifies the real ASGI entry point on 3.12, the build,
the frontend asset and the query and review APIs. A live platform deployment
still requires a final smoke and browser check.

## Render deployment

For Render, select this public GitHub repository and Docker runtime; use
the repository root and free instance plan, default Docker command, and
`/api/health` for the health check. No secrets, databases or paid resources
are required. The blueprint `render.yaml` describes the same service.
Free services may sleep after inactivity. Do not enable auto-deployment
until verifying the first live release.

The demonstration does not offer an autonomous service connected to real data.
