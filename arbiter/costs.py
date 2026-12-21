"""Cost and latency accounting (Week 5).

Every verdict stores its tokens (all attempts, repairs included), what it cost when
first made (always $0 here: free tiers and a local model) and, for fresh calls,
its latency. From those this module reports, per judge:
- tokens per judgment and the **list-price equivalent** per 1,000 judgments
  (what the same tokens would cost at the provider's paid rate; never charged),
- what was actually recorded as spent (must be $0),
- p50 / p95 latency of fresh calls, and throughput: measured on the run, and the
  ceiling the free tier's rate limits allow.
"""

from __future__ import annotations

import numpy as np

from arbiter import pricing
from arbiter.store import ResultStore
from arbiter.types import Verdict


def _pct(x: list[float], q: float) -> float:
    return float(np.percentile(x, q)) if x else float("nan")


def judgment_costs(judge_name: str, verdicts: list[Verdict]) -> dict:
    """Per-judgment tokens and list-price equivalent over these verdicts (each counted once)."""
    n = len(verdicts)
    tin = sum(v.input_tokens for v in verdicts)
    tout = sum(v.output_tokens for v in verdicts)
    usd = pricing.list_price_usd(judge_name, tin, tout)
    return {
        "n": n,
        "input_tokens_per_judgment": tin / n if n else float("nan"),
        "output_tokens_per_judgment": tout / n if n else float("nan"),
        "attempts_per_judgment": sum(v.attempts for v in verdicts) / n if n else float("nan"),
        "list_usd_total": usd,
        "list_usd_per_1k": (usd / n * 1000) if (usd is not None and n) else None,
        "recorded_usd": sum(v.cost_usd for v in verdicts),
    }


def fresh_latencies(store: ResultStore, run_ids: list[str], variant: str = "base") -> dict[str, float]:
    """case id -> latency of the call that first produced the verdict (cache hits carry none)."""
    out: dict[str, float] = {}
    for rid in run_ids:
        for v in store.verdicts(rid, variant):
            if not v.cached and v.latency_s > 0 and v.case_id not in out:
                out[v.case_id] = v.latency_s
    return out


def latency_stats(lat: list[float]) -> dict:
    return {"n_fresh": len(lat), "p50_s": _pct(lat, 50), "p95_s": _pct(lat, 95),
            "mean_s": float(np.mean(lat)) if lat else float("nan")}


def measured_throughput(store: ResultStore, run_id: str) -> dict | None:
    """Fresh judgments per minute over the run's own wall time (the run's limits and concurrency included)."""
    run = store.get_run(run_id)
    wall = run.get("wall_time_s") or 0
    fresh = sum(1 for v in store.verdicts(run_id) if not v.cached and v.attempts > 0)
    if wall <= 0 or fresh < 20:
        return None
    return {"run_id": run_id, "fresh": fresh, "wall_s": wall, "per_min": fresh / wall * 60}


def rate_ceiling(run: dict) -> dict:
    """Judgments per minute the config's own limits allow: min(requests/minute, concurrency x 60 / latency)."""
    judge, rt = run["config"].get("judge", {}), run["config"].get("runtime", {})
    return {"requests_per_minute": judge.get("requests_per_minute") or None, "concurrency": rt.get("concurrency", 1)}


def spend_summary(store: ResultStore) -> dict:
    """Every run in the store: recorded spend (must be $0) and the list-price equivalent of the fresh calls."""
    by_judge: dict[str, dict] = {}
    for r in store.list_runs():
        full = store.get_run(r["run_id"])
        name = full["judge_name"]
        if name.startswith(("baseline:", "fake:")):
            continue
        variant = (full["config"].get("probe") or {}).get("kind", "none")
        variants = ["base"] if variant == "none" else [store.run_variant(r["run_id"])]
        d = by_judge.setdefault(name, {"runs": 0, "fresh_calls": 0, "input_tokens": 0, "output_tokens": 0,
                                       "recorded_usd": 0.0})
        d["runs"] += 1
        for var in variants:
            for v in store.verdicts(r["run_id"], var):
                d["recorded_usd"] += v.marginal_cost_usd
                if not v.cached and v.attempts > 0:
                    d["fresh_calls"] += 1
                    d["input_tokens"] += v.input_tokens
                    d["output_tokens"] += v.output_tokens
    for name, d in by_judge.items():
        d["list_usd"] = pricing.list_price_usd(name, d["input_tokens"], d["output_tokens"])
    return by_judge
