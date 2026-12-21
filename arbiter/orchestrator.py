"""Eval orchestrator: runs a judge over a dataset split and stores every verdict.

- Concurrency: a thread pool sends several judge calls at once (API calls are
  I/O bound). Only the main thread writes to the result store.
- Resumable: each verdict is committed as soon as it arrives. If a run is
  interrupted (Ctrl-C, crash, rate limit), `--resume RUN_ID` judges only the
  missing cases. Cases that failed with an API error are retried; parse
  failures and refusals are final, because they are real model behaviour.
- Reproducible: a fresh run of the same config is served from the cache, so it
  costs $0 and returns identical verdicts. `compare_runs` checks this.
"""

from __future__ import annotations

import time
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Callable

from arbiter.cache import JudgeCache
from arbiter.config import RunConfig
from arbiter.data import datasets, mtbench
from arbiter.judges import build_judge
from arbiter.judges.base import Judge, ModelClient, PaidProviderBlocked, QuotaExhaustedError
from arbiter.store import ResultStore
from arbiter.types import PairwiseCase, ScoreCase, Verdict

FAIL_FAST_AFTER = 5


def _cases_for(cfg: RunConfig) -> list:
    cases = mtbench.select_groups(datasets.load(cfg.dataset.name, cfg.dataset.split), cfg.dataset.groups)
    return mtbench.select_cases(cases, cfg.dataset.limit)


def check_compatible(cfg: RunConfig, judge: Judge) -> None:
    """Refuse setups that can't mean anything, before a run record is created."""
    mode = datasets.mode_of(cfg.dataset.name)
    template = getattr(judge, "template", None)
    # A plain pointwise template can also score the reference set (it just ignores the gold answers),
    # which lets single-answer and reference-based grading judge exactly the same answers.
    if template is not None and template.mode != mode and not (template.mode == "pointwise" and mode == "reference"):
        raise ValueError(f"template {template.ref} is for {template.mode} judging, but dataset "
                         f"{cfg.dataset.name!r} is for {mode}")
    if cfg.probe.active and mode != "pairwise":
        raise ValueError("bias probes are defined for pairwise runs only")
    if getattr(judge, "strategy", None) == "always_a" and mode != "pairwise":
        raise ValueError("the always_a baseline only exists for pairwise runs")


def run_benchmark(
    cfg: RunConfig,
    *,
    resume: str | None = None,
    client: ModelClient | None = None,
    cases: list[PairwiseCase] | list[ScoreCase] | None = None,
    dataset_hash: str | None = None,
    log: Callable[[str], None] = print,
) -> dict:
    """Run (or resume) one benchmark. Returns a summary dict.

    `client`, `cases` and `dataset_hash` can be injected by tests; normally
    they come from the config.
    """
    store = ResultStore(cfg.runtime.results_db)
    cache = JudgeCache(cfg.runtime.cache_db)
    try:
        # build_judge enforces the free-only lock before anything is sent.
        judge: Judge = build_judge(cfg.judge, cache=cache, client=client, allow_paid=cfg.runtime.allow_paid,
                                   cache_only=cfg.runtime.cache_only)
        check_compatible(cfg, judge)
        all_cases = cases if cases is not None else _cases_for(cfg)
        probe = cfg.probe
        if probe.active:  # bias probe: judge a transformed copy of every case
            all_cases = [probe.apply(c) for c in all_cases]
        variant = probe.variant
        ds_hash = dataset_hash or datasets.fingerprint(cfg.dataset.name)
        judge_desc = judge.describe()  # for Ollama this also checks the server and model are there
        fingerprint = cfg.fingerprint(ds_hash, judge_desc)

        if resume:
            run = store.get_run(resume)
            if run["fingerprint"] != fingerprint:
                raise ValueError(
                    f"run {resume} was made with a different config, dataset or template; "
                    "resume it with the original config"
                )
            run_id = resume
            by_id = {c.case_id: c for c in all_cases}
            done_ids = store.done_case_ids(run_id, variant)
            todo_ids = [cid for cid in run["case_ids"] if cid not in done_ids]
            todo = [by_id[cid] for cid in todo_ids]
            log(f"Resuming {run_id}: {len(todo)} of {len(run['case_ids'])} cases left")
        else:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
            # Fingerprint prefix groups runs of one experiment; the random suffix keeps ids unique.
            run_id = f"{cfg.name}-{stamp}-{fingerprint[:6]}-{uuid.uuid4().hex[:4]}"
            store.create_run(
                run_id, cfg.name, fingerprint, cfg.to_dict(), judge.name, judge_desc,
                cfg.dataset.name, ds_hash, cfg.dataset.split, [c.case_id for c in all_cases],
            )
            todo = all_cases
            what = f" ({probe.kind} probe, variant {variant!r})" if probe.active else ""
            log(f"Run {run_id}: judging {len(todo)} cases with {judge.name}{what}")

        t0 = time.perf_counter()
        statuses: Counter = Counter()
        marginal = 0.0
        done = 0
        first_error: str | None = None
        aborted = False
        quota_hit: str | None = None
        interrupted = False
        pool = ThreadPoolExecutor(max_workers=max(1, cfg.runtime.concurrency))
        try:
            futures = {pool.submit(judge.judge, c): c for c in todo}
            for fut in as_completed(futures):
                case = futures[fut]
                if fut.cancelled():  # skipped after a stop; stays open for --resume
                    continue
                try:
                    v: Verdict = fut.result()
                except (QuotaExhaustedError, PaidProviderBlocked) as e:
                    # Free daily quota used up, or the paid-plan tripwire fired: stop
                    # cleanly. Unjudged cases stay open for --resume.
                    if quota_hit is None:
                        quota_hit = str(e)
                        log(f"Stopping: {e}\n  Resume later with: --resume {run_id}")
                        for f in futures:
                            f.cancel()
                    continue
                except Exception as e:  # a bug in a judge must not lose the rest of the run
                    v = Verdict(case_id=case.case_id, status="error", error=f"{type(e).__name__}: {e}")
                v.variant = variant
                store.save_verdict(run_id, v)
                statuses[v.status] += 1
                marginal += v.marginal_cost_usd
                done += 1
                if v.status == "error" and first_error is None:
                    first_error = v.error
                # Fail fast: if the first few calls all fail (bad key, wrong model id,
                # provider down), stop instead of burning through every case.
                if done == FAIL_FAST_AFTER and statuses["error"] == done:
                    aborted = True
                    log(f"Stopping: the first {done} calls all failed. First error: {first_error}")
                    for f in futures:
                        f.cancel()
                    break
                if done % 50 == 0 or done == len(todo):
                    log(f"  {done}/{len(todo)} judged, spent ${marginal:.4f} so far")
        except KeyboardInterrupt:
            interrupted = True
            log("Interrupted. Finished verdicts are saved; resume with --resume " + run_id)
            pool.shutdown(wait=False, cancel_futures=True)
        finally:
            pool.shutdown(wait=True, cancel_futures=True)
        wall = time.perf_counter() - t0

        remaining = len(store.get_run(run_id)["case_ids"]) - len(store.done_case_ids(run_id, variant))
        status = "complete" if remaining == 0 else "incomplete"
        store.finish_run(run_id, status, wall)

        summary = {
            "run_id": run_id,
            "status": status,
            "judged_now": done,
            "remaining": remaining,
            "statuses": dict(statuses),
            "cache_hits": cache.hits,
            "cache_misses": cache.misses,
            "marginal_cost_usd": round(marginal, 6),
            "wall_time_s": round(wall, 2),
            "judgments_per_s": round(done / wall, 2) if wall > 0 else None,
            "aborted": aborted or quota_hit is not None,
            "first_error": first_error,
            "quota_exhausted": quota_hit,
        }
        if interrupted:
            raise KeyboardInterrupt
        return summary
    finally:
        store.close()
        cache.close()


def compare_runs(store: ResultStore, run_a: str, run_b: str) -> dict:
    """Do two runs give the same verdict on every shared case? (Reproducibility check.)"""
    va = {v.case_id: v for v in store.verdicts(run_a, store.run_variant(run_a))}
    vb = {v.case_id: v for v in store.verdicts(run_b, store.run_variant(run_b))}
    shared = sorted(va.keys() & vb.keys())
    diffs = [cid for cid in shared
             if (va[cid].status, va[cid].verdict, va[cid].scores) != (vb[cid].status, vb[cid].verdict, vb[cid].scores)]
    return {
        "shared_cases": len(shared),
        "identical": len(shared) - len(diffs),
        "different": len(diffs),
        "different_case_ids": diffs[:20],
        "marginal_cost_a": round(sum(v.marginal_cost_usd for v in va.values()), 6),
        "marginal_cost_b": round(sum(v.marginal_cost_usd for v in vb.values()), 6),
        "cached_share_b": round(sum(v.cached for v in vb.values()) / max(1, len(vb)), 4),
    }
