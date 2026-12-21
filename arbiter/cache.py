"""Content-addressed judge-call cache.

Every model call is keyed by a SHA-256 hash of everything that can change its
output:

    cache schema version
    provider, model id, and generation settings (max_tokens, temperature, ...)
    prompt template ref and content hash
    the exact system prompt and messages sent

If any of these change, the key changes and the call is made fresh. If none
change, the stored reply is returned: no API call, no cost, identical result.
That is what makes a benchmark re-run free and exactly reproducible.

What is NOT in the key, on purpose: the run id, timestamps, the case id, and
the dataset name. Two runs that send the same prompt share one cached answer.

Failed calls (network errors, 5xx) are never cached, so they are retried on
the next run. Refusals and malformed replies ARE cached: they are real model
outputs, and replaying them keeps re-runs identical.

The cache lives in its own SQLite file, separate from results, so you can
delete results without losing answers you paid for.
"""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

from arbiter.hashing import canonical_json, sha256_text
from arbiter.types import ModelResponse

if TYPE_CHECKING:
    from arbiter.judges.base import ModelClient

CACHE_SCHEMA_VERSION = 1


def cache_key(identity: dict, system: str, messages: list[dict], key_extra: dict | None = None) -> str:
    payload = {
        "cache_schema": CACHE_SCHEMA_VERSION,
        "identity": identity,
        "extra": key_extra or {},
        "system": system,
        "messages": messages,
    }
    return sha256_text(canonical_json(payload))


class JudgeCache:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute(
            """CREATE TABLE IF NOT EXISTS judge_cache (
                key TEXT PRIMARY KEY,
                provider TEXT, model TEXT,
                request_json TEXT,
                response_text TEXT,
                input_tokens INTEGER, output_tokens INTEGER,
                cost_usd REAL, latency_s REAL, stop_reason TEXT,
                created_at TEXT
            )"""
        )
        self._conn.commit()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> ModelResponse | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT response_text, input_tokens, output_tokens, cost_usd, latency_s, stop_reason, model "
                "FROM judge_cache WHERE key = ?",
                (key,),
            ).fetchone()
        if row is None:
            return None
        text, tin, tout, cost, lat, stop, model = row
        return ModelResponse(
            text=text, input_tokens=tin, output_tokens=tout, cost_usd=cost, latency_s=lat,
            stop_reason=stop, model=model, cached=True, cache_key=key,
        )

    def put(self, key: str, request: dict, resp: ModelResponse) -> None:
        with self._lock:
            # INSERT OR IGNORE: if two threads raced on the same key, the first answer wins.
            self._conn.execute(
                "INSERT OR IGNORE INTO judge_cache VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    key, request["identity"].get("provider"), resp.model, canonical_json(request),
                    resp.text, resp.input_tokens, resp.output_tokens, resp.cost_usd, resp.latency_s,
                    resp.stop_reason, datetime.now(timezone.utc).isoformat(timespec="seconds"),
                ),
            )
            self._conn.commit()

    def stats(self) -> dict:
        with self._lock:
            n, cost = self._conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(cost_usd), 0) FROM judge_cache"
            ).fetchone()
        return {"entries": n, "stored_cost_usd": cost, "hits": self.hits, "misses": self.misses}

    def close(self) -> None:
        self._conn.close()


class CachedClient:
    """Wraps any ModelClient. Looks up the cache first; calls the model only on a miss."""

    def __init__(self, inner: ModelClient, cache: JudgeCache, cache_only: bool = False):
        self.inner = inner
        self.cache = cache
        self.cache_only = cache_only  # refuse to call the model on a miss (reproduction runs)
        self.provider = inner.provider
        self.model = inner.model
        self.billing = getattr(inner, "billing", "paid")

    def identity(self) -> dict:
        return self.inner.identity()

    def complete(self, system: str, messages: list[dict], key_extra: dict | None = None) -> ModelResponse:
        identity = self.inner.identity()
        key = cache_key(identity, system, messages, key_extra)
        hit = self.cache.get(key)
        if hit is not None:
            self.cache.hits += 1
            return hit
        self.cache.misses += 1
        if self.cache_only:
            from arbiter.judges.base import CacheOnlyMiss

            raise CacheOnlyMiss("cache-only run: this call is not in the cache, so nothing was sent")
        resp = self.inner.complete(system, messages, key_extra)  # may raise JudgeCallError: not cached
        resp.cache_key = key
        resp.cached = False
        request = {"identity": identity, "extra": key_extra or {}, "system": system, "messages": messages}
        self.cache.put(key, request, resp)
        return resp
