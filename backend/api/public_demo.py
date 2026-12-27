"""Explicit public, synthetic-data-only application; never mount the local intake router."""
from __future__ import annotations

import os
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

from fastapi import APIRouter, FastAPI, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import Headers

from backend.agents.esim_guard import EsimGuardedExtractor
from backend.agents.intake import process_file, scan
from backend.agents.orchestrator import AgentOrchestrator
from backend.api.contracts import GuardReplay, PendingItem, ReplayReviewQueue
from backend.api.main import dashboard_router, get_orchestrator
from backend.api.live_demo import HostedDemo, SAMPLES
from backend.config.paths import BENCHMARKS_DIR, DEMO_DIR, PROJECT_ROOT
from backend.storage.intake import SCHEMA, reviews
from scripts.evaluate_esim_review_holdout import GoldOracle, load_frozen_fixture


def run_guard_replay() -> tuple[GuardReplay, tuple[PendingItem, ...]]:
    """Execute the real guard and SQLite deduplication, not a live model.

    Only frozen, digest-validated fictional samples are read. The gold-backed
    extractor is an explicitly artificial provider; it is not a measure of AI
    accuracy. Neither the DB nor any input in this replay comes from a visitor.
    """
    fixture = BENCHMARKS_DIR / "esim-validation-v2"
    gold, _, _, _ = load_frozen_fixture(fixture)
    oracle = GoldOracle()
    guard = EsimGuardedExtractor(oracle)
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(SCHEMA)
        states = Counter()
        for case in gold["cases"]:
            oracle.case = case
            state = process_file(db, fixture / "inbox" / case["filename"], guard)
            states[state] += 1
        if states["failed"] or states["invalid"]:
            raise RuntimeError("The frozen synthetic replay failed")
        accepted = db.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        transitions = len(reviews(db))
        pending = tuple(
            PendingItem(message_id=mid, scope=scope, reason=reason,
                        proposed_status=status, quote=quote)
            for mid, scope, reason, status, quote in db.execute(
                """SELECT message_id,scope,reason,proposed_status,quote
                   FROM pending_interpretations ORDER BY rowid DESC"""
            )
        )
        replay_counts = scan(db, fixture / "inbox", guard)
        return GuardReplay(
            files=sum(states.values()), states=dict(states),
            accepted_facts=accepted, transitions=transitions,
            replay_mutations=sum(replay_counts.values())
        ), pending



class LimitPostBody:
    """Bound actual ASGI body bytes, even when a reverse proxy strips length."""

    maximum = 8192

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)

        content_lengths = Headers(scope=scope).getlist("content-length")
        if content_lengths:
            try:
                if len(content_lengths) != 1 or int(content_lengths[0]) < 0:
                    raise ValueError
                if int(content_lengths[0]) > self.maximum:
                    return await JSONResponse({"detail": "Query body too large"}, 413)(scope, receive, send)
            except ValueError:
                return await JSONResponse({"detail": "Invalid request length"}, 400)(scope, receive, send)

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            data = message.get("body", b"")
            if len(body) + len(data) > self.maximum:
                return await JSONResponse({"detail": "Query body too large"}, 413)(scope, receive, send)
            body.extend(data)
            if not message.get("more_body", False):
                break
        consumed = False

        async def bounded_receive():
            nonlocal consumed
            if consumed:
                return await receive()
            consumed = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        return await self.app(scope, bounded_receive, send)


def create_public_app(frontend_dir: Path | None = None) -> FastAPI:
    """Create a separate public app using only bundled synthetic fixtures."""
    dist = (frontend_dir or PROJECT_ROOT / "frontend" / "dist").resolve()
    if not (dist / "index.html").is_file() or not (dist / "assets").is_dir():
        raise RuntimeError("Build the public frontend before serving it")

    # Never consult dashboard_paths(), runtime files, environment overrides,
    # provider settings, or AI_CHIEF_PUBLIC_REVIEW_DB in this application.
    graph = DEMO_DIR / "graph.json"
    truth = DEMO_DIR / "truth.json"
    if not graph.is_file() or not truth.is_file():
        raise RuntimeError("Missing bundled synthetic fixtures")
    demo = AgentOrchestrator(graph, truth)
    if not demo.graph.number_of_nodes() or not demo.truth.entries:
        raise RuntimeError("Invalid bundled synthetic dashboard")
    replay, pending = run_guard_replay()
    hosted = HostedDemo(os.getenv("GROQ_API_KEY"))

    public = FastAPI(title="AI Chief of Staff — Synthetic Demo", docs_url=None,
                     redoc_url=None, openapi_url=None)
    # Only the analytical API is mounted; the local review router is excluded.
    expected_routes = {
        ("/api/info", "GET"), ("/api/query", "POST"),
        ("/api/graph/stats", "GET"), ("/api/graph/nodes", "GET"),
        ("/api/graph/edges", "GET"), ("/api/changes", "GET"),
        ("/api/conflicts/detect", "POST"), ("/api/overload/{person_email}", "GET"),
        ("/api/health", "GET"),
    }
    safe_router = APIRouter()
    for route in dashboard_router.routes:
        methods = getattr(route, "methods", set())
        if methods and all((route.path, method) in expected_routes for method in methods):
            safe_router.routes.append(route)
    if len(safe_router.routes) != len(expected_routes):
        raise RuntimeError("Public API route contract changed")
    public.include_router(safe_router)
    public.dependency_overrides[get_orchestrator] = lambda: demo

    public.add_middleware(LimitPostBody)

    @public.middleware("http")
    async def public_boundary(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; font-src 'self'; connect-src 'self'; "
            "object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
        )
        if request.url.path.startswith("/api/") and not (
            request.url.path.startswith("/api/live-demo/") and "Cache-Control" in response.headers
        ):
            response.headers["Cache-Control"] = "no-store"
        return response

    @public.get("/api/intake/review-queue", response_model=ReplayReviewQueue)
    def synthetic_review(limit: int = Query(30, ge=1, le=100)):
        return ReplayReviewQueue(enabled=True, total=len(pending), items=list(pending[:limit]),
                           mode="synthetic_oracle_replay", replay=replay)

    @public.get("/api/live-demo/{sample_id}", include_in_schema=False)
    def hosted_sample(sample_id: str, request: Request):
        if sample_id not in SAMPLES:
            return JSONResponse({"detail": "Unknown sample"}, status_code=404)
        # Exact canonical path, no prompt/query/body/auth or cache-key variations.
        if (request.scope.get("query_string") or
                (request.scope.get("raw_path") is not None and
                 request.scope["raw_path"] != f"/api/live-demo/{sample_id}".encode())
                or request.headers.get("content-length", "0") != "0"
                or "transfer-encoding" in request.headers or "authorization" in request.headers
                or request.headers.get("sec-fetch-site") == "cross-site"
                or request.headers.get("accept", "*/*") not in {"*/*", "application/json"}):
            return JSONResponse({"detail": "Only the fixed sample is allowed"}, status_code=400)
        result, ttl = hosted.run(sample_id)
        headers = {"Cache-Control": "public, max-age=0, s-maxage=" + str(ttl)} if ttl else {"Cache-Control": "no-store"}
        return JSONResponse(result, headers=headers)

    public.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    # Only known client-side routes and the two public site assets are served.
    # Unknown API paths and paths to code/data/secrets remain genuine 404s.
    @public.get("/favicon.svg", include_in_schema=False)
    def favicon():
        return FileResponse(dist / "favicon.svg")

    @public.get("/robots.txt", include_in_schema=False)
    def robots():
        return FileResponse(dist / "robots.txt")

    @public.get("/", include_in_schema=False)
    @public.get("/graph", include_in_schema=False)
    @public.get("/agent", include_in_schema=False)
    @public.get("/changes", include_in_schema=False)
    @public.get("/conflicts", include_in_schema=False)
    @public.get("/review", include_in_schema=False)
    def frontend():
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})

    return public


def main() -> None:
    """Render's PORT is supplied at runtime; the local launcher stays local."""
    import uvicorn

    uvicorn.run(create_public_app(), host="0.0.0.0", port=int(os.getenv("PORT", "10000")),
                limit_concurrency=24, access_log=False)


if __name__ == "__main__":
    main()
