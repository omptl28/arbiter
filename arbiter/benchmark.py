"""Full benchmark (Week 6): reproduce every headline experiment from the cache and check it.

`arbiter benchmark` re-runs each entry of MANIFEST with `cache_only` on, so no
model is ever called and no free quota is used. Each new run is compared verdict
by verdict with the earlier complete run that has the same fingerprint. The
result goes to reports/full_benchmark.md|json, and then every summary report and
the dashboard are rebuilt.

Qwen entries need the Ollama server running (Arbiter reads the model's digest to
build the cache key; no model is loaded). If it isn't running, those entries are
skipped and say so.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

QWEN, GEMINI, GROQ = "configs/ollama_qwen35_9b", "configs/gemini_flash_lite", "configs/groq_gptoss120b"


@dataclass
class Entry:
    label: str
    config: str
    args: dict = field(default_factory=dict)
    week: int = 1


def _hosted_limit(store, config: str) -> int | None:
    """The largest --limit a complete pairwise run of this config has on the test split."""
    from arbiter.config import load_config

    name = load_config(config).name
    best = None
    for r in store.list_runs():
        if r["status"] != "complete" or r["split"] != "test" or r["run_id"].split("-20")[0] != name:
            continue
        lim = store.get_run(r["run_id"])["config"]["dataset"].get("limit") or 0
        best = lim if best is None else max(best, lim)
    return best


def manifest(store) -> list[Entry]:
    out = [
        Entry("Qwen pairwise, full test split", f"{QWEN}.toml", {}, 1),
        Entry("Qwen position probe, full split", f"{QWEN}.toml", {"probe": "position"}, 3),
        Entry("Qwen verbosity probe, full split", f"{QWEN}.toml", {"probe": "verbosity"}, 3),
        Entry("Qwen pairwise, 50-case sample", f"{QWEN}.toml", {"limit": 50}, 1),
        Entry("Qwen reference-based", f"{QWEN}_reference.toml", {}, 4),
        Entry("Qwen single answer", f"{QWEN}_single.toml", {}, 4),
        Entry("Qwen HelpSteer2 rubric", f"{QWEN}_pointwise.toml", {}, 4),
    ]
    for cfg, who in ((GEMINI, "Gemini"), (GROQ, "Groq")):
        lim = _hosted_limit(store, f"{cfg}.toml")
        out.append(Entry(f"{who} pairwise, 50-case sample", f"{cfg}.toml", {"limit": 50}, 1))
        if lim and lim != 50:
            out.append(Entry(f"{who} pairwise, {lim}-case sample", f"{cfg}.toml", {"limit": lim}, 6 if lim > 180 else 5))
        out += [
            Entry(f"{who} position probe, 50 cases", f"{cfg}.toml", {"limit": 50, "probe": "position"}, 3),
            Entry(f"{who} verbosity probe, 50 cases", f"{cfg}.toml", {"limit": 50, "probe": "verbosity"}, 3),
            Entry(f"{who} reference-based, 6 questions", f"{cfg}_reference.toml", {"groups": 6}, 4),
            Entry(f"{who} single answer, 6 questions", f"{cfg}_single.toml", {"groups": 6}, 4),
            Entry(f"{who} HelpSteer2 rubric, 30 prompts", f"{cfg}_pointwise.toml", {"groups": 30}, 4),
        ]
    for strat in ("longer", "random", "always_a"):
        out.append(Entry(f"Baseline: {strat.replace('_', ' ')}", f"configs/baseline_{strat}.toml", {}, 2))
    out += [Entry("Baseline: longer, verbosity probe", "configs/baseline_longer.toml", {"probe": "verbosity"}, 3),
            Entry("Baseline: longer, HelpSteer2", "configs/baseline_longer.toml", {"dataset": "helpsteer2"}, 4)]
    return out


def _signature(run: dict) -> tuple:
    probe = (run["config"].get("probe") or {}).get("kind", "none")
    return (run["judge_name"], run["dataset"], run["split"], probe, run["judge"].get("template", ""),
            tuple(sorted(run["case_ids"])))


def _previous(store, new_run_id: str) -> tuple[str | None, str]:
    """The original run: the oldest complete run with the same fingerprint, or with the same judge, data, probe
    and exact case set (runs from before a fingerprint-formula change). Runs are listed oldest first."""
    new = store.get_run(new_run_id)
    for r in store.list_runs():
        if r["run_id"] == new_run_id or r["status"] != "complete":
            continue
        old = store.get_run(r["run_id"])
        if old["fingerprint"] == new["fingerprint"]:
            return r["run_id"], "fingerprint"
        if _signature(old) == _signature(new):
            return r["run_id"], "same judge and cases"
    return None, ""


def run_entry(e: Entry, db: str, log=lambda m: None) -> dict:
    from arbiter.config import apply_overrides, load_config
    from arbiter.judges.base import JudgeCallError
    from arbiter.orchestrator import compare_runs, run_benchmark
    from arbiter.store import ResultStore

    cfg = apply_overrides(load_config(e.config), cache_only=True, **e.args)
    cfg.runtime.results_db = db
    row = {"label": e.label, "week": e.week, "config": e.config, "args": e.args}
    t0 = time.time()
    try:
        s = run_benchmark(cfg, log=log)
    except (JudgeCallError, ValueError, OSError) as err:  # e.g. Ollama not running: nothing was run
        row.update(status="skipped", reason=str(err).splitlines()[0][:200])
        return row
    row.update(run_id=s["run_id"], status=s["status"], cases=s["judged_now"], statuses=s["statuses"],
               cache_hits=s.get("cache_hits", 0), cache_misses=s.get("cache_misses", 0),
               spent_usd=s.get("marginal_cost_usd", 0.0), wall_s=round(time.time() - t0, 2))
    store = ResultStore(db)
    try:
        prev, how = _previous(store, s["run_id"])
        row["original_run"], row["matched_by"] = prev, how
        if prev:
            c = compare_runs(store, prev, s["run_id"])
            row["compare"] = {"shared": c["shared_cases"], "identical": c["identical"], "different": c["different"]}
    finally:
        store.close()
    return row


def full_benchmark(db: str = "store/results.sqlite", only: str | None = None, log=print) -> dict:
    from arbiter.store import ResultStore

    store = ResultStore(db)
    try:
        entries = [e for e in manifest(store) if not only or only.lower() in e.label.lower()]
    finally:
        store.close()
    rows = []
    for i, e in enumerate(entries, 1):
        log(f"[{i}/{len(entries)}] {e.label}")
        rows.append(run_entry(e, db))
        r = rows[-1]
        log("    " + (f"skipped: {r['reason']}" if r["status"] == "skipped" else
                     f"{r['cases']} cases, {r['cache_misses']} misses, ${r['spent_usd']:.2f}, "
                     f"identical to {r.get('original_run') or 'no earlier run'}: {r.get('compare')}"))
    done = [r for r in rows if r["status"] != "skipped"]
    return {
        "entries": rows,
        "summary": {
            "entries": len(rows), "reproduced": len(done), "skipped": len(rows) - len(done),
            "cases": sum(r["cases"] for r in done),
            "model_calls": sum(r["cache_misses"] for r in done),
            "spent_usd": sum(r["spent_usd"] for r in done),
            "all_identical": all(r.get("compare") and r["compare"].get("different", 1) == 0 for r in done if r.get("original_run")),
            "wall_s": round(sum(r.get("wall_s", 0) for r in done), 1),
        },
    }


def render_benchmark_markdown(res: dict) -> str:
    s = res["summary"]
    L = ["# Full benchmark: every headline experiment, reproduced from the cache", "",
         f"- **{s['reproduced']} of {s['entries']} experiments re-run**, {s['cases']:,} judgments in {s['wall_s']:.0f} s.",
         f"- **Model calls: {s['model_calls']}. Spent: ${s['spent_usd']:.2f}.** Every run used `--cache-only`, so a "
         "call missing from the cache would have been an error, never a request.",
         f"- **Identical to the original runs: {'yes' if s['all_identical'] else 'NO, see below'}** "
         "(verdict by verdict, and scores for the score modes).", "",
         "| Week | Experiment | Cases | Statuses | Model calls | Spent | Original run | Identical |",
         "|---:|---|---:|---|---:|---:|---|---|"]
    for r in res["entries"]:
        if r["status"] == "skipped":
            L.append(f"| {r['week']} | {r['label']} | | skipped: {r['reason']} | | | | |")
            continue
        c = r.get("compare") or {}
        ident = f"{c.get('identical', 0):,} / {c.get('shared', 0):,}" if c else "no earlier run"
        if c and r.get("matched_by") == "same judge and cases":
            ident += "¹"
        st = ", ".join(f"{k} {v}" for k, v in r["statuses"].items())
        L.append(f"| {r['week']} | {r['label']} | {r['cases']:,} | {st} | {r['cache_misses']} | ${r['spent_usd']:.2f} | "
                 f"`{r.get('original_run') or ''}` | {ident} |")
    if any(r.get("matched_by") == "same judge and cases" for r in res["entries"]):
        L += ["", "¹ Matched on the same judge, dataset, probe and exact case set: the original run was fingerprinted "
              "under the Week 1 formula, before the fingerprint gained more fields."]
    L.append("")
    return "\n".join(L)


def save_benchmark(res: dict, out_dir: str | Path = "reports") -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    md, js = out / "full_benchmark.md", out / "full_benchmark.json"
    md.write_text(render_benchmark_markdown(res))
    js.write_text(json.dumps(res, indent=2, default=float) + "\n")
    return md, js
