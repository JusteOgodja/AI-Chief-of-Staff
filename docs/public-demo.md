# Public synthetic demonstration

The local workflow and its optional autonomous folder worker remain separate
from the public deployment. The public application:

- Uses the committed fictional graph and truth snapshots, never local runtime
  files, custom data paths or the optional local review database.
- Executes the existing analytical agents with rule-based query routing and
  exposes only their bounded read-only API. No external writes, mailboxes,
  arbitrary AI-provider calls are enabled. The optional hosted experiment described
  below is restricted to three frozen message IDs. Query text is not persisted by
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
No model credentials, databases or persistent disks are required for the
reference replay. The optional hosted experiment uses one server-only credential. Keep the personal, non-commercial demonstration on Hobby.

The public API runs as an on-demand function; it does not host an always-on
intake process. Middleware remains active for the bundled static assets.
The GitHub workflow verifies the real ASGI entry point on 3.12, the build,
the frontend asset and the query and review APIs. A live platform deployment
still requires a final smoke and browser check.

## Optional hosted extraction with Groq Free

The public Needs review page includes a separate model experiment, independent
of the reference replay and the local folder worker. With no key it explicitly
uses reference replay. To enable actual inference:

1. Create a dedicated Groq **Free** organization/project and key; do not upgrade
   or add a payment method. Check the current limits for GPT-OSS 20B in the
   [Groq Console](https://console.groq.com/docs/rate-limits). The free service
   rejects requests beyond its quota. Do not use an account with billable usage.
2. Add an environment variable named `GROQ_API_KEY` in Vercel, **Production
   only** (not Preview, not a VITE_ variable). Redeploy. Neither browser nor
   repository receives the key. Remove the variable and redeploy to disable.
3. Configure the included **Hobby** WAF rate-limiting rule before enabling the
   key: path starts with `/api/live-demo/`, count by IP, 3 allowed requests per
   10 minutes, reject when exceeded. This is the single included Hobby rule;
   no upgrade. See [Vercel WAF limits](https://vercel.com/docs/vercel-firewall/vercel-waf/rate-limiting).
4. Open Needs review and choose a sample. Run it once; the response must label
   actual hosted inference, model and timestamp, or explicitly explain fallback.

The only model target is the Groq Chat Completions endpoint with
`openai/gpt-oss-20b`, strict JSON schema, one request per cold sample, no tools,
no redirects or retries, a 700 completion-token limit and bounded response size.
The only accepted IDs are `a1`, `a3`, `b3`; server-side digest validation
fixes the source. The existing guard sends only screened passages, verifies
verbatim evidence and handles uncertain clauses. No mailboxes, visitor prompts,
private data, writes or catalog updates are allowed. Groq's [data controls](https://console.groq.com/docs/your-data)
can disable retention for system reliability/abuse; only fictional data is sent.

Successful results are timestamped and cached for up to 24 hours using the
shared Vercel CDN and an in-process bounded cache with single-flight locking.
Provider failure uses reference replay with a visible reason, and a 429
prevents further calls in that instance for one hour. Regional caches and WAF
counters are best-effort, not a global quota; the dedicated free-provider hard
cap remains the final enforcement. A distributed client may exhaust the free
allowance temporarily, but must never trigger paid usage. There is no scheduled
request or background LLM, and no public arbitrary model API.

A response from a successful live call can be checked (operator opt-in to one
real free-provider request):

```sh
python scripts/smoke_public.py --url https://ai-chief-of-staff-gamma.vercel.app --hosted live
```

Use `--hosted replay` only against a deliberate no-key deployment. The recorded
18-message local-model evaluation remains separate; hosted sample results are
not a measured accuracy benchmark.

## Render deployment

For Render, select this public GitHub repository and Docker runtime; use
the repository root and free instance plan, default Docker command, and
`/api/health` for the health check. No secrets, databases or paid resources
are required. The blueprint `render.yaml` describes the same service.
Free services may sleep after inactivity. Do not enable auto-deployment
until verifying the first live release.

The demonstration does not offer an autonomous service connected to real data.
