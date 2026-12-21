"""Week 6: cache-only runs and the full-benchmark reproduction check."""

from dataclasses import replace

from arbiter.benchmark import _previous, render_benchmark_markdown
from arbiter.judges.fake import FakeClient
from arbiter.orchestrator import compare_runs, run_benchmark
from arbiter.store import ResultStore


def _run(cfg, cases, client, cache_only=False):
    c = replace(cfg, runtime=replace(cfg.runtime, cache_only=cache_only))
    return run_benchmark(c, cases=cases, client=client, dataset_hash="h", log=lambda m: None)


def test_cache_only_rerun_makes_no_calls_and_is_identical(fake_cfg, cases):
    first = _run(fake_cfg, cases, FakeClient())
    client = FakeClient()
    again = _run(fake_cfg, cases, client, cache_only=True)
    assert client.calls == 0 and again["cache_misses"] == 0 and again["marginal_cost_usd"] == 0
    store = ResultStore(fake_cfg.runtime.results_db)
    try:
        c = compare_runs(store, first["run_id"], again["run_id"])
        assert c["different"] == 0 and c["identical"] == len(cases)
        prev, how = _previous(store, again["run_id"])
        assert prev == first["run_id"] and how == "fingerprint"  # the original, not a later copy
    finally:
        store.close()


def test_cache_only_refuses_uncached_calls(fake_cfg, cases):
    half = cases[: len(cases) // 2]
    _run(fake_cfg, half, FakeClient())
    client = FakeClient()
    s = _run(fake_cfg, cases, client, cache_only=True)
    assert client.calls == 0  # nothing was ever sent
    assert s["statuses"].get("ok") == len(half)
    assert s["statuses"].get("error", 0) > 0 and s["marginal_cost_usd"] == 0


def test_benchmark_markdown_flags_differences():
    rows = [{"label": "A", "week": 1, "status": "complete", "cases": 10, "statuses": {"ok": 10}, "cache_misses": 0,
             "spent_usd": 0.0, "original_run": "r0", "matched_by": "same judge and cases",
             "compare": {"shared": 10, "identical": 10, "different": 0}},
            {"label": "B", "week": 3, "status": "skipped", "reason": "Ollama not running"}]
    res = {"entries": rows, "summary": {"entries": 2, "reproduced": 1, "skipped": 1, "cases": 10, "model_calls": 0,
                                        "spent_usd": 0.0, "all_identical": True, "wall_s": 1.0}}
    md = render_benchmark_markdown(res)
    assert "Model calls: 0" in md and "10 / 10¹" in md and "skipped: Ollama not running" in md
    res["summary"]["all_identical"] = False
    assert "NO, see below" in render_benchmark_markdown(res)
