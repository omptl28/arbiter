"""Command-line interface.

    arbiter data fetch                 download MT-Bench human judgments, build cases
    arbiter data stats                 case counts, splits, human-human ceiling
    arbiter run CONFIG [--limit N]     run a benchmark from a TOML config
    arbiter run CONFIG --resume ID     finish an interrupted run
    arbiter runs                       list runs
    arbiter report RUN_ID              agreement report (Markdown + JSON in reports/)
    arbiter compare RUN_A RUN_B        check two runs gave identical verdicts
    arbiter leaderboard                compare judges on a split
    arbiter bias [RUN_ID]              bias probes: one run's report, or a table across judges
    arbiter modes                      pairwise vs single-answer vs reference grading, same cases
    arbiter calibration [RUN_ID]       ECE, Brier and a reliability diagram (SVG) for one run, or all judges
    arbiter panel                      judge panel vs best single judge, cost accounting, cost-quality chart
    arbiter dashboard [--export FILE]  local web dashboard (FastAPI, 127.0.0.1), or a static HTML export
    arbiter benchmark                  reproduce every headline experiment from the cache and check it ($0)
    arbiter templates list|lock        show templates / lock new versions
    arbiter cache stats                cache size and stored cost
    arbiter doctor                     check keys, Ollama and the free-only lock
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from collections import Counter


def _load_env() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv()  # reads GROQ_API_KEY and GEMINI_API_KEY from a local .env file, if present
    except ImportError:
        pass


def cmd_data(args) -> int:
    from arbiter.data import mtbench
    from arbiter.report import agreement_stats, _pct
    from arbiter.metrics.agreement import human_human_pairs

    if args.action == "fetch":
        print(json.dumps(mtbench.fetch(force=args.force), indent=2))
        return 0
    cases = mtbench.load_cases()
    print(f"cases: {len(cases)}  votes: {sum(len(c.human_votes) for c in cases)}")
    print("by split:", dict(Counter(c.split for c in cases)))
    print("by turn:", dict(Counter(c.turn for c in cases)))
    print("votes per case:", dict(sorted(Counter(len(c.human_votes) for c in cases).items())))
    print("human labels:", dict(Counter(v.label for c in cases for v in c.human_votes)))
    for split in ("dev", "test"):
        sub = [c for c in cases if c.split == split]
        st = agreement_stats(human_human_pairs(sub), n_boot=1000)
        print(f"human-human ({split}): with ties {_pct(st['with_ties']['accuracy'])}, "
              f"no ties {_pct(st['no_ties']['accuracy'])}")
    return 0


def cmd_run(args) -> int:
    from arbiter.config import load_config
    from arbiter.orchestrator import run_benchmark

    from arbiter.config import apply_overrides

    cfg = apply_overrides(load_config(args.config), limit=args.limit, groups=args.groups, split=args.split,
                          dataset=args.dataset, probe=args.probe, concurrency=args.concurrency,
                          cache_only=args.cache_only)
    from arbiter.judges.base import JudgeCallError, PaidProviderBlocked

    try:
        summary = run_benchmark(cfg, resume=args.resume)
    except (PaidProviderBlocked, JudgeCallError, ValueError) as e:
        print(f"Not started: {e}", file=sys.stderr)
        return 2
    print(json.dumps(summary, indent=2))
    if summary.get("quota_exhausted"):
        print(f"\nFree daily quota reached; nothing was charged. Resume tomorrow with --resume {summary['run_id']}")
    if summary["statuses"].get("error"):
        print(f"\n{summary['statuses']['error']} case(s) hit API errors. Re-run with --resume {summary['run_id']}")
    if not args.no_report and summary["status"] == "complete":
        return _report(summary["run_id"], cfg.runtime.results_db)
    return 0


def _report(run_id: str, db: str) -> int:
    from arbiter.report import build_report, render_markdown, save_report
    from arbiter.score_report import build_score_report, render_score_markdown, save_score_report
    from arbiter.store import ResultStore

    store = ResultStore(db)
    try:
        pairwise = store.run_mode(run_id) == "pairwise"
        r = build_report(store, run_id) if pairwise else build_score_report(store, run_id)
    finally:
        store.close()
    md, js = save_report(r) if pairwise else save_score_report(r)
    print(render_markdown(r) if pairwise else render_score_markdown(r))
    print(f"Saved {md} and {js}")
    return 0


def cmd_report(args) -> int:
    return _report(args.run_id, args.db)


def cmd_runs(args) -> int:
    from arbiter.store import ResultStore

    store = ResultStore(args.db)
    for r in store.list_runs():
        print(f"{r['run_id']:<60} {r['judge_name']:<28} {r['split']:<5} {r['status']:<10} "
              f"{r['n_verdicts']:>5} verdicts  ${r['marginal_cost_usd']:.4f}")
    store.close()
    return 0


def cmd_compare(args) -> int:
    from arbiter.orchestrator import compare_runs
    from arbiter.store import ResultStore

    store = ResultStore(args.db)
    res = compare_runs(store, args.run_a, args.run_b)
    store.close()
    print(json.dumps(res, indent=2))
    return 0 if res["different"] == 0 else 1


def cmd_leaderboard(args) -> int:
    from arbiter.report import leaderboard
    from arbiter.store import ResultStore
    from pathlib import Path

    store = ResultStore(args.db)
    text = leaderboard(store, args.split)
    store.close()
    Path("reports").mkdir(exist_ok=True)
    Path(f"reports/leaderboard_{args.split}.md").write_text(text)
    print(text)
    return 0


def cmd_bias(args) -> int:
    from pathlib import Path

    from arbiter.bias_report import bias_table, build_bias_report, render_bias_markdown, save_bias_report
    from arbiter.store import ResultStore

    store = ResultStore(args.db)
    try:
        if args.run_id:
            r = build_bias_report(store, args.run_id)
            md, js = save_bias_report(r)
            print(render_bias_markdown(r))
            print(f"Saved {md} and {js}")
        else:
            text = bias_table(store, args.split)
            Path("reports").mkdir(exist_ok=True)
            Path(f"reports/bias_table_{args.split}.md").write_text(text)
            print(text)
    except (KeyError, ValueError) as e:
        print(f"Can't build the bias report: {e}", file=sys.stderr)
        return 2
    finally:
        store.close()
    return 0


def cmd_modes(args) -> int:
    from pathlib import Path

    from arbiter.score_report import modes_table
    from arbiter.store import ResultStore

    store = ResultStore(args.db)
    try:
        text = modes_table(store, args.split)
    finally:
        store.close()
    Path("reports").mkdir(exist_ok=True)
    Path(f"reports/modes_{args.split}.md").write_text(text)
    print(text)
    return 0


def cmd_panel(args) -> int:
    from arbiter.panel_report import build_panel_report, render_panel_markdown, save_panel_report
    from arbiter.store import ResultStore

    store = ResultStore(args.db)
    try:
        r = build_panel_report(store, args.split, n_boot=args.n_boot)
    finally:
        store.close()
    if len(r["judges"]) < 2:
        print("A panel needs at least two LLM judges with complete pairwise runs on this split.", file=sys.stderr)
        return 1
    md, js, svg = save_panel_report(r)
    print(render_panel_markdown(r))
    print(f"Saved {md}, {js}" + (f" and {svg}" if svg else ""))
    return 0


def cmd_dashboard(args) -> int:
    if args.export:
        from arbiter.dashboard.page import load_svgs, render_page
        from arbiter.dashboard.snapshot import build_snapshot
        from arbiter.store import ResultStore

        store = ResultStore(args.db)
        try:
            snap = build_snapshot(store, args.split, args.reports)
        finally:
            store.close()
        out = Path(args.export)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_page(snap, load_svgs(snap, args.reports), live=False))
        print(f"Wrote {out} ({out.stat().st_size // 1024} KB): open it in a browser, no server needed.")
        return 0
    try:
        import uvicorn

        from arbiter.dashboard.app import create_app
    except ImportError:
        print("The dashboard server needs FastAPI and Uvicorn: .venv/bin/pip install -e \".[web]\". "
              "Or write a static page with --export reports/dashboard.html", file=sys.stderr)
        return 1
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print(f"Note: serving on {args.host}, reachable from other machines on the network. The dashboard is "
              "read-only and shows no keys.", file=sys.stderr)
    print(f"Arbiter dashboard on http://{args.host}:{args.port} (Ctrl-C to stop). Building the snapshot first...")
    app = create_app(args.db, args.split, args.reports, warm=True)
    print("Ready.")
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


def cmd_benchmark(args) -> int:
    from arbiter.benchmark import full_benchmark, render_benchmark_markdown, save_benchmark

    res = full_benchmark(args.db, args.only)
    md, js = save_benchmark(res)
    print()
    print(render_benchmark_markdown(res))
    print(f"Saved {md} and {js}")
    if not args.no_reports:
        from arbiter.dashboard.page import load_svgs, render_page
        from arbiter.dashboard.snapshot import build_snapshot
        from arbiter.store import ResultStore

        store = ResultStore(args.db)
        try:
            snap = build_snapshot(store, "test", "reports")
        finally:
            store.close()
        Path("reports/dashboard.html").write_text(render_page(snap, load_svgs(snap, "reports"), live=False))
        print("Rebuilt the summary reports and reports/dashboard.html")
    s = res["summary"]
    return 0 if s["all_identical"] and s["model_calls"] == 0 else 1


def cmd_calibration(args) -> int:
    from arbiter.calibration_report import (build_calibration_report, calibration_table, render_calibration_markdown,
                                            save_calibration_report)
    from arbiter.store import ResultStore
    from pathlib import Path

    store = ResultStore(args.db)
    try:
        if args.run_id:
            r = build_calibration_report(store, args.run_id)
            md, js, svg = save_calibration_report(r)
            print(render_calibration_markdown(r))
            print(f"Saved {md}, {js}" + (f" and {svg}" if svg else ""))
        else:
            text = calibration_table(store, args.split)
            Path("reports").mkdir(exist_ok=True)
            Path(f"reports/calibration_table_{args.split}.md").write_text(text)
            print(text)
    except (KeyError, ValueError) as e:
        print(f"Can't build the calibration report: {e}", file=sys.stderr)
        return 2
    finally:
        store.close()
    return 0


def cmd_templates(args) -> int:
    from arbiter import templates

    if args.action == "lock":
        print(json.dumps(templates.write_lock(), indent=2))
        return 0
    lock = templates.read_lock()
    for ref, t in templates.available().items():
        state = "locked" if lock.get(ref) == t.content_hash else ("DRIFTED" if ref in lock else "unlocked")
        print(f"{ref:<16} {t.mode:<10} {t.content_hash[:12]}  {state}  {t.description}")
    return 0


def cmd_doctor(args) -> int:
    """Check the free-only setup without sending any model requests."""
    import os
    from pathlib import Path

    from arbiter.config import load_config
    from arbiter.judges import build_client
    from arbiter.judges.base import JudgeCallError

    def line(ok: bool | None, msg: str) -> None:
        print(("  OK    " if ok else "  NOTE  " if ok is None else "  FIX   ") + msg)

    print("Keys and environment (values are never printed):")
    from arbiter.judges.keys import key_problem

    for var in ("GEMINI_API_KEY", "GROQ_API_KEY"):
        problem = key_problem(var, os.environ.get(var))
        line(problem is None, f"{var} is set and looks right (format only; the provider checks it on first use)"
             if problem is None else problem)
    if os.environ.get("GROQ_BASE_URL"):
        line(None, "GROQ_BASE_URL is set; Arbiter ignores it and always uses https://api.groq.com")
    if os.environ.get("GOOGLE_API_KEY"):
        line(None, "GOOGLE_API_KEY is set; Arbiter ignores it and uses only GEMINI_API_KEY")
    for var in ("GOOGLE_GENAI_USE_VERTEXAI", "GOOGLE_GENAI_USE_ENTERPRISE"):
        if os.environ.get(var):
            line(None, f"{var} is set; Arbiter ignores it and always uses the free AI Studio endpoint")

    print("\nConfigs:")
    for path in sorted(Path("configs").glob("*.toml")):
        cfg = load_config(path)
        if cfg.judge.kind == "baseline":
            line(True, f"{path.name}: baseline, no model calls")
            continue
        try:
            client = build_client(cfg.judge)
        except ValueError as e:
            line(False, f"{path.name}: {e}")
            continue
        if client.billing != "free":
            state = "PAID, allowed by allow_paid" if cfg.runtime.allow_paid else "paid, blocked (free-only lock)"
            line(None if not cfg.runtime.allow_paid else False, f"{path.name}: {client.provider}:{client.model}, {state}")
            continue
        if client.provider == "ollama":
            try:
                client.digest()
                line(True, f"{path.name}: ollama:{client.model} is downloaded (free, local)")
            except JudgeCallError as e:
                line(False, f"{path.name}: {e}")
            continue
        line(True, f"{path.name}: {client.provider}:{client.model} (free)")
    return 0


def cmd_cache(args) -> int:
    from arbiter.cache import JudgeCache

    c = JudgeCache(args.cache_db)
    print(json.dumps(c.stats(), indent=2))
    c.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    _load_env()
    p = argparse.ArgumentParser(prog="arbiter", description="LLM-as-judge evaluation platform")
    sub = p.add_subparsers(dest="cmd", required=True)
    db_default = "store/results.sqlite"

    d = sub.add_parser("data", help="dataset commands")
    d.add_argument("action", choices=["fetch", "stats"])
    d.add_argument("--force", action="store_true", help="re-download even if the raw file exists")
    d.set_defaults(func=cmd_data)

    r = sub.add_parser("run", help="run a benchmark from a config")
    r.add_argument("config")
    r.add_argument("--limit", type=int, help="judge only N cases (fixed sample)")
    r.add_argument("--groups", type=int, help="judge every case of N questions/prompts (fixed sample)")
    r.add_argument("--split", choices=["dev", "test", "all"])
    r.add_argument("--dataset", choices=["mtbench_human", "mtbench_single", "mtbench_reference", "helpsteer2"],
                   help="override the config's dataset (e.g. run a baseline on a score dataset)")
    r.add_argument("--concurrency", type=int)
    r.add_argument("--resume", metavar="RUN_ID")
    r.add_argument("--probe", choices=["position", "verbosity"],
                   help="bias probe: judge each case with the answers swapped, or with one answer padded")
    r.add_argument("--cache-only", action="store_true",
                   help="never call a model: answer from the cache only (a miss is an error; nothing is sent)")
    r.add_argument("--no-report", action="store_true")
    r.set_defaults(func=cmd_run)

    rp = sub.add_parser("report", help="agreement report for a run")
    rp.add_argument("run_id")
    rp.add_argument("--db", default=db_default)
    rp.set_defaults(func=cmd_report)

    rs = sub.add_parser("runs", help="list runs")
    rs.add_argument("--db", default=db_default)
    rs.set_defaults(func=cmd_runs)

    cp = sub.add_parser("compare", help="check two runs gave identical verdicts")
    cp.add_argument("run_a")
    cp.add_argument("run_b")
    cp.add_argument("--db", default=db_default)
    cp.set_defaults(func=cmd_compare)

    lb = sub.add_parser("leaderboard", help="compare judges on a split")
    lb.add_argument("--split", default="test", choices=["dev", "test", "all"])
    lb.add_argument("--db", default=db_default)
    lb.set_defaults(func=cmd_leaderboard)

    bi = sub.add_parser("bias", help="bias report for a base run, or a bias table across judges")
    bi.add_argument("run_id", nargs="?", help="base run id; omit for the table")
    bi.add_argument("--split", default="test", choices=["dev", "test", "all"])
    bi.add_argument("--db", default="store/results.sqlite")
    bi.set_defaults(func=cmd_bias)

    mo = sub.add_parser("modes", help="pairwise vs single-answer vs reference grading on the same cases")
    mo.add_argument("--split", default="test", choices=["dev", "test"])
    mo.add_argument("--db", default=db_default)
    mo.set_defaults(func=cmd_modes)

    pa = sub.add_parser("panel", help="judge panel vs best single judge, with cost and latency")
    pa.add_argument("--split", default="test", choices=["dev", "test"])
    pa.add_argument("--n-boot", type=int, default=2000)
    pa.add_argument("--db", default=db_default)
    pa.set_defaults(func=cmd_panel)

    da = sub.add_parser("dashboard", help="local web dashboard (FastAPI), or --export a static HTML page")
    da.add_argument("--host", default="127.0.0.1")
    da.add_argument("--port", type=int, default=8000)
    da.add_argument("--export", metavar="FILE", help="write a self-contained HTML page instead of serving")
    da.add_argument("--split", default="test", choices=["dev", "test"])
    da.add_argument("--reports", default="reports")
    da.add_argument("--db", default=db_default)
    da.set_defaults(func=cmd_dashboard)

    be = sub.add_parser("benchmark", help="reproduce every headline experiment from the cache (no model calls) and check it")
    be.add_argument("--only", help="run only experiments whose label contains this text")
    be.add_argument("--no-reports", action="store_true", help="skip rebuilding the summary reports and dashboard")
    be.add_argument("--db", default=db_default)
    be.set_defaults(func=cmd_benchmark)

    ca = sub.add_parser("calibration", help="ECE, Brier and a reliability diagram for a run, or a table across judges")
    ca.add_argument("run_id", nargs="?", help="pairwise base run id; omit for the table")
    ca.add_argument("--split", default="test", choices=["dev", "test", "all"])
    ca.add_argument("--db", default=db_default)
    ca.set_defaults(func=cmd_calibration)

    t = sub.add_parser("templates", help="prompt templates")
    t.add_argument("action", choices=["list", "lock"])
    t.set_defaults(func=cmd_templates)

    dr = sub.add_parser("doctor", help="check keys, Ollama and the free-only lock (no model calls)")
    dr.set_defaults(func=cmd_doctor)

    c = sub.add_parser("cache", help="judge-call cache")
    c.add_argument("action", choices=["stats"])
    c.add_argument("--cache-db", default="store/cache.sqlite")
    c.set_defaults(func=cmd_cache)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
