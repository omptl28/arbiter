"""Everything the dashboard shows, computed from the result store (no model calls).

`build_snapshot` regenerates the summary reports (leaderboard, bias, modes,
calibration, panel and cost) the same way the CLI commands do, writes them to
`reports/`, and returns one JSON-able dict: headline numbers, each report as
HTML, the charts, and the list of runs. Building it takes about ten seconds.
"""

from __future__ import annotations

import datetime as dt
import math
import re
from pathlib import Path

from arbiter.dashboard.md import to_html

SVG_NAME = re.compile(r"^[\w.+-]+\.svg$")


def _pt(c) -> float | None:
    if not c or c.get("point") is None:
        return None
    v = c["point"]
    return None if isinstance(v, float) and math.isnan(v) else float(v)


def _ci(c) -> dict | None:
    return None if _pt(c) is None else {"point": float(c["point"]), "lo": float(c["lo"]), "hi": float(c["hi"])}


def _headline_run(store, split: str) -> dict | None:
    """The LLM judge's largest complete base pairwise run on the split (the full-split run, if there is one)."""
    from arbiter.data import datasets
    from arbiter.probes import probe_from_config

    best = None
    for r in store.list_runs():
        if r["split"] != split or r["status"] != "complete":
            continue
        full = store.get_run(r["run_id"])
        if full["judge"].get("kind") != "llm" or not datasets.is_pairwise(full["dataset"]):
            continue
        if probe_from_config(full["config"].get("probe")).active:
            continue
        if best is None or len(full["case_ids"]) > len(best["case_ids"]):
            best = full
    return best


def build_snapshot(store, split: str = "test", reports_dir: str | Path = "reports", n_boot: int = 1000) -> dict:
    from arbiter import costs
    from arbiter.bias_report import bias_table, build_bias_report
    from arbiter.calibration_report import build_calibration_report, calibration_table
    from arbiter.panel_report import build_panel_report, render_panel_markdown, save_panel_report
    from arbiter.report import build_report, leaderboard
    from arbiter.score_report import modes_table, paired_mode_differences

    out_dir = Path(reports_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    texts = {
        "leaderboard": leaderboard(store, split, n_boot=n_boot),
        "bias": bias_table(store, split, n_boot=n_boot),
        "modes": modes_table(store, split, n_boot=n_boot),
        "calibration": calibration_table(store, split, n_boot=n_boot, out_dir=out_dir),
    }
    for name, fname in (("leaderboard", "leaderboard"), ("bias", "bias_table"), ("modes", "modes"),
                        ("calibration", "calibration_table")):
        (out_dir / f"{fname}_{split}.md").write_text(texts[name])
    panel = build_panel_report(store, split, n_boot=max(n_boot, 2000)) if _two_llm_judges(store, split) else None
    if panel:
        save_panel_report(panel, out_dir)
        texts["panel"] = render_panel_markdown(panel)

    # headline numbers, each taken from a report above
    tiles = []
    tb = 2000  # headline numbers use the same resample count as the per-run reports
    head = _headline_run(store, split)
    if head:
        rid, judge = head["run_id"], head["judge_name"]
        rep = build_report(store, rid, n_boot=tb)
        a, h = rep["agreement"]["no_ties"]["accuracy"], rep["human_ceiling"]["no_ties"]["accuracy"]
        tiles.append({"label": "Agreement with experts", "value": _pt(a), "fmt": "pct", "ci": _ci(a),
                      "note": f"{_short(judge)}, {rep['coverage']['scored']:,} cases, no ties. "
                              f"Experts agree with each other {100 * _pt(h):.1f}%.", "tab": "leaderboard"})
        try:
            b = build_bias_report(store, rid, n_boot=tb)
            flip = (b.get("position") or {}).get("flip_rate")
            if _pt(flip) is not None:
                tiles.append({"label": "Position flip rate", "value": _pt(flip), "fmt": "pct", "ci": _ci(flip),
                              "note": f"{_short(judge)} changes its verdict this often when the answers swap places.",
                              "tab": "bias"})
        except (ValueError, KeyError):
            pass
        diffs = [d for d in paired_mode_differences(store, split, n_boot=tb)
                 if d["judge"] == judge and d["a"] == "reference" and d["b"] == "pairwise"]
        if diffs:
            d = diffs[0]["difference"]
            tiles.append({"label": "Gain from a gold answer", "value": _pt(d), "fmt": "pts", "ci": _ci(d),
                          "note": f"{_short(judge)}, reference-based minus pairwise, {diffs[0]['n_pairs']} "
                                  "math/reasoning/coding pairs, ties included.", "tab": "modes"})
        try:
            c = build_calibration_report(store, rid, n_boot=tb)
            if c["stats"]:
                w = c["stats"]["with_ties"]
                tiles.append({"label": "Calibration error (ECE)", "value": _pt(w["ece"]), "fmt": "num",
                              "ci": _ci(w["ece"]),
                              "note": f"{_short(judge)} states {100 * w['mean_confidence']:.0f}% confidence and matches "
                                      f"{100 * w['accuracy']:.0f}% of votes. 0 is calibrated.", "tab": "calibration"})
        except ValueError:
            pass
    if panel:
        full = next((r for r in panel["rows"] if r["kind"] == "panel-majority" and len(r["members"]) == len(panel["judges"])), None)
        if full and "vs_best" in full:
            d = full["vs_best"]["with_ties"]
            tiles.append({"label": "Panel vs best single judge", "value": _pt(d), "fmt": "pts", "ci": _ci(d),
                          "note": f"Majority of {len(panel['judges'])} judges minus {panel['best_single']}, "
                                  f"{panel['n_common']} shared cases, ties included.", "tab": "panel"})
    spend = costs.spend_summary(store)
    recorded = sum(d["recorded_usd"] for d in spend.values())
    listed = sum(d["list_usd"] or 0 for d in spend.values())
    tiles.append({"label": "Money spent", "value": recorded, "fmt": "usd", "ci": None,
                  "note": f"Every judge ran free. The same calls at paid list prices: ${listed:.2f}.", "tab": "panel"})

    figures = {}
    for key, pattern in (("reliability", f"reliability_{split}_*cases.svg"), ("frontier", f"frontier_{split}.svg")):
        found = sorted(out_dir.glob(pattern), key=lambda p: -_cases_in(p.name))
        if found:
            figures[key] = found[0].name

    runs = []
    for r in store.list_runs():
        full = store.get_run(r["run_id"])
        runs.append({"run_id": r["run_id"], "judge": full["judge_name"], "dataset": full["dataset"],
                     "split": r["split"], "status": r["status"], "cases": len(full["case_ids"]),
                     "probe": (full["config"].get("probe") or {}).get("kind", "none"),
                     "template": full["judge"].get("template", ""), "created": full.get("created_at", "")})
    runs.reverse()  # newest first

    sections = [
        ("leaderboard", "Leaderboard", "Agreement with MT-Bench expert votes. Judges are compared only on identical case sets."),
        ("bias", "Bias", "Position, verbosity and self-preference bias, each one number with a 95% CI."),
        ("modes", "Judging modes", "Pairwise vs single-answer vs reference-based grading on the same pairs and votes."),
        ("calibration", "Calibration", "Does the judge's stated confidence match how often it is right?"),
        ("panel", "Panel & cost", "Several judges by vote against the best single judge, with cost and latency."),
    ]
    return {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "split": split,
        "tiles": tiles,
        "sections": [{"id": sid, "title": title, "intro": intro, "html": to_html(_drop_title(texts[sid]), 1)}
                     for sid, title, intro in sections if sid in texts],
        "figures": figures,
        "runs": runs,
        "spend": {"recorded_usd": recorded, "list_usd": listed},
    }


def _two_llm_judges(store, split: str) -> bool:
    from arbiter.panel_report import _llm_pairwise_runs

    return len(_llm_pairwise_runs(store, split)) >= 2


def _cases_in(name: str) -> int:
    m = re.search(r"_(\d+)cases\.svg$", name)
    return int(m.group(1)) if m else 0


def _drop_title(md: str) -> str:
    """The section heading replaces the report's own '# ...' title."""
    lines = md.splitlines()
    return "\n".join(lines[1:]) if lines and lines[0].startswith("# ") else md


def _short(judge: str) -> str:
    from arbiter.panel_report import short

    return short(judge)
