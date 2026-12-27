"""Opt-in hosted extraction for a tiny, immutable fictional demonstration."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import requests

from backend.agents.contracts import Extraction
from backend.agents.esim_guard import EsimGuardedExtractor
from backend.agents.intake import process_file
from backend.config.paths import BENCHMARKS_DIR
from backend.providers.intake import SYSTEM
from backend.storage.intake import SCHEMA
from scripts.evaluate_esim_review_holdout import GoldOracle, load_frozen_fixture

MODEL = "openai/gpt-oss-20b"
URL = "https://api.groq.com/openai/v1/chat/completions"
SAMPLES = {"a1": "Confirmed catalogue", "a3": "Confirmed price, provisional allowance",
           "b3": "Allowance and validity change"}
SUCCESS_TTL = 86400
FAILURE_TTL = 300
QUOTA_TTL = 3600
RESPONSE_LIMIT = 32768
MAX_TOKENS = 700
SCHEMA_JSON = {
    "type": "object", "additionalProperties": False, "required": ["facts"],
    "properties": {"facts": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "required": ["field", "value", "quote"],
        "properties": {"field": {"type": "string", "enum": ["data_gb", "validity_days", "price"]},
                       "value": {"type": "string"}, "quote": {"type": "string"}}}}},
}


class HostedUnavailable(Exception):
    """Safe status codes only; never retain provider response or credentials."""


class GroqExtractor:
    """One bounded request to an immutable endpoint, with no retries or tools."""

    def __init__(self, key: str):
        self.key = key
        self.completed = False
        self.reason = "provider_unavailable"
        self.calls = 0

    def __call__(self, body: str) -> str:
        if self.calls or len(body.encode("utf-8")) > 8000:
            raise HostedUnavailable("input_limit")
        self.calls += 1
        try:
            deadline = time.monotonic() + 18
            with requests.Session() as session:
                session.trust_env = False
                with session.post(
                    URL, headers={"Authorization": f"Bearer {self.key}"},
                    json={"model": MODEL, "messages": [
                        {"role": "system", "content": SYSTEM},
                        {"role": "user", "content": json.dumps({"message": body}, ensure_ascii=False)}
                    ], "response_format": {"type": "json_schema", "json_schema": {
                        "name": "esim_claims", "strict": True, "schema": SCHEMA_JSON}},
                        "reasoning_effort": "low", "max_completion_tokens": MAX_TOKENS,
                        "stream": False},
                    allow_redirects=False, timeout=(3, 8), stream=True,
                ) as response:
                    if response.status_code == 429:
                        self.reason = "free_quota"
                        raise HostedUnavailable(self.reason)
                    if response.status_code != 200:
                        raise HostedUnavailable(self.reason)
                    raw = bytearray()
                    for chunk in response.iter_content(4096):
                        if len(raw) + len(chunk) > RESPONSE_LIMIT or time.monotonic() > deadline:
                            self.reason = "invalid_response"
                            raise HostedUnavailable(self.reason)
                        raw.extend(chunk)
            response_json = json.loads(raw)
            if response_json.get("model") != MODEL:
                raise ValueError("Unexpected model")
            choice = response_json["choices"][0]
            if choice["finish_reason"] != "stop":
                raise ValueError("Incomplete")
            extraction = Extraction.model_validate_json(choice["message"]["content"])
            if any(f.field not in ("data_gb", "validity_days", "price") for f in extraction.facts):
                raise ValueError("Unknown field")
            self.completed = True
            return extraction.model_dump_json()
        except HostedUnavailable:
            raise
        except (requests.RequestException, ValueError, KeyError, TypeError, IndexError):
            # The caller sees a fixed reason, never upstream content/headers.
            self.reason = "provider_unavailable"
            raise HostedUnavailable(self.reason) from None


def _execute(path: Path, provider) -> dict:
    """Use the actual worker and evidence validation in an isolated database."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(SCHEMA)
        state = process_file(db, path, EsimGuardedExtractor(provider))
        facts = [{"field": f, "value": v, "quote": q} for f, v, q in db.execute(
            "SELECT field,value,quote FROM facts ORDER BY field")]
        pending = [{"reason": r, "quote": q} for r, q in db.execute(
            "SELECT reason,quote FROM pending_interpretations")]
        replay = process_file(db, path, EsimGuardedExtractor(provider))
        return {"state": state, "facts": facts, "pending": pending, "replay_same_state": replay == state}


class HostedDemo:
    """Per-instance coalescing plus bounded cache; provider Free quota is the hard cap."""

    def __init__(self, key: str | None, clock=time.monotonic):
        fixture = BENCHMARKS_DIR / "esim-validation-v2"
        gold, inbound, _, _ = load_frozen_fixture(fixture)
        self.entries = {case["message_id"]: (fixture / "inbox" / case["filename"], case,
                                              inbound[case["message_id"]].body)
                        for case in gold["cases"] if case["message_id"] in SAMPLES}
        if set(self.entries) != set(SAMPLES):
            raise RuntimeError("Unexpected hosted demo sample identities")
        self.key = key
        self.clock = clock
        self.lock = threading.Lock()
        self.cache: dict[str, tuple[float, dict, int]] = {}
        self.quota_until = 0.0
        self.references = {}
        for sid, (path, case, body) in self.entries.items():
            oracle = GoldOracle()
            oracle.case = case
            self.references[sid] = _execute(path, oracle)

    def _response(self, sid: str, mode: str, reason: str | None, result: dict) -> dict:
        return {
            "sample_id": sid, "label": SAMPLES[sid], "source": self.entries[sid][2],
            "mode": mode, "model": MODEL if mode == "groq_inference" else None,
            "generated_at": datetime.now(timezone.utc).isoformat() if mode == "groq_inference" else None,
            "fallback_reason": reason, **result,
        }

    def fallback(self, sid, reason):
        return self._response(sid, "reference_replay", reason, self.references[sid])

    def run(self, sid: str) -> tuple[dict, int]:
        if not self.key:
            return self.fallback(sid, "not_configured"), FAILURE_TTL
        if not self.lock.acquire(blocking=False):
            return self.fallback(sid, "busy"), 0
        try:
            now = self.clock()
            cached = self.cache.get(sid)
            if cached and cached[0] > now:
                # Preserve inference timestamp across cache hits, not a fresh claim.
                return cached[1], max(1, min(cached[2], int(cached[0] - now)))
            if now < self.quota_until:
                return self.fallback(sid, "free_quota"), FAILURE_TTL
            provider = GroqExtractor(self.key)
            result = _execute(self.entries[sid][0], provider)
            if provider.completed and result["state"] in {"processed", "pending_review", "no_claims"}:
                response = self._response(sid, "groq_inference", None, result)
                ttl = SUCCESS_TTL
            else:
                # A guard may turn provider failure into review. Never label that
                # run as a successful model response or hide the fallback.
                reason = provider.reason if provider.calls else "not_invoked"
                response = self.fallback(sid, reason)
                ttl = QUOTA_TTL if reason == "free_quota" else FAILURE_TTL
                if reason == "free_quota":
                    self.quota_until = self.clock() + ttl
            self.cache[sid] = (self.clock() + ttl, response, ttl)
            return response, ttl
        finally:
            self.lock.release()
