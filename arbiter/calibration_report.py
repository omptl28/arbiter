"""Calibration reports (Week 4): one pairwise run, or a table across judges.

Writes reports/calibration_<run>.md|json and reports/reliability_<run>.svg, or
reports/calibration_table_<split>.md and one reliability diagram per case set.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from arbiter.bias_report import find_probe_runs
from arbiter.data import datasets, mtbench
from arbiter.metrics.calibration import calibration_stats
from arbiter.plots import reliability_svg
from arbiter.probes import flip_label, probe_from_config
from arbiter.store import ResultStore

HEADLINE = "with_ties"  # the setup the template's confidence was defined against


def _consistent_ids(store: ResultStore, base_run_id: str) -> tuple[set[str] | None, str | None]:
    swap = find_probe_runs(store, base_run_id).get("position")
    if not swap:
        return None, None
    b = {v.case_id: v.verdict for v in store.verdicts(base_run_id) if v.status == "ok"}
    s = {v.case_id: v.verdict for v in store.verdicts(swap, "swapped") if v.status == "ok"}
    return {c for c in b.keys() & s.keys() if b[c] == flip_label(s[c])}, swap


def build_calibration_report(store: ResultStore, run_id: str, cases=None, n_boot: int = 2000) -> dict:
    run = store.get_run(run_id)
    if not datasets.is_pairwise(run["dataset"]):
        raise ValueError(f"{run_id} is a score-mode run; calibration uses the pairwise judge's stated confidence")
    if probe_from_config(run["config"].get("probe")).active:
        raise ValueError(f"{run_id} is a bias-probe run; pass its base run")
    cases = cases if cases is not None else mtbench.load_cases()
    by_id = {c.case_id: c for c in cases}
    verdicts = store.verdicts(run_id)
    with_conf = [v for v in verdicts if v.status == "ok" and v.confidence is not None]
    consistent, swap = _consistent_ids(store, run_id)
    return {
        "run_id": run_id, "judge": run["judge_name"], "split": run["split"], "n_cases": len(run["case_ids"]),
        "verdicts_with_confidence": len(with_conf), "position_probe_run": swap,
        "stats": calibration_stats(by_id, verdicts, n_boot, consistent) if with_conf else None,
    }


def _ci(c: dict, pct: bool = False, signed: bool = False) -> str:
    if c is None or c["point"] is None or math.isnan(c["point"]):
        return "n/a"
    f = (lambda x: f"{100 * x:+.1f}" if signed else f"{100 * x:.1f}") if pct else (lambda x: f"{x:.3f}")
    unit = "%" if pct else ""
    return f"{f(c['point'])}{unit} [{f(c['lo'])}, {f(c['hi'])}]"


def render_calibration_markdown(r: dict) -> str:
    L = [f"# Calibration: `{r['judge']}`", "",
         f"- Run: `{r['run_id']}` ({r['split']} split, {r['n_cases']} cases, "
         f"{r['verdicts_with_confidence']} verdicts with a stated confidence)",
         f"- Reliability diagram: `reliability_{r['run_id']}.svg`", "",
         "One row per (verdict, expert vote) pair, as in the agreement tables. "
         "95% cluster-bootstrap CIs, resampling questions. ECE uses 10 equal-width confidence bins.", ""]
    st = r["stats"]
    if not st:
        return "\n".join(L + ["This judge states no confidence (a baseline), so there is nothing to calibrate.", ""])
    L += ["| Measure | With ties (as the confidence is defined) | No ties |", "|---|---|---|"]
    w, n = st["with_ties"], st["no_ties"]
    rows = [("Vote pairs", f"{w['n_pairs']}", f"{n['n_pairs']}"),
            ("Mean stated confidence", f"{100 * w['mean_confidence']:.1f}%", f"{100 * n['mean_confidence']:.1f}%"),
            ("Share of votes matched (accuracy)", f"{100 * w['accuracy']:.1f}%", f"{100 * n['accuracy']:.1f}%"),
            ("**Overconfidence** (confidence − accuracy)", f"**{_ci(w['gap'], True, True)}**", _ci(n["gap"], True, True)),
            ("**ECE**", f"**{_ci(w['ece'])}**", _ci(n["ece"])),
            ("MCE (bins with ≥ 20 pairs)", f"{w['mce']:.3f}", f"{n['mce']:.3f}"),
            ("Brier score", _ci(w["brier"]), _ci(n["brier"])),
            ("AUROC of stated confidence (0.5 = no signal)", _ci(w["auroc"]), _ci(n["auroc"])),
            ("Share of pairs at confidence ≥ 0.95", f"{100 * w['share_at_or_above_0_95']:.1f}%",
             f"{100 * n['share_at_or_above_0_95']:.1f}%")]
    L += [f"| {a} | {b} | {c} |" for a, b, c in rows]
    oc = w.get("order_consistency")
    if oc:
        L += ["", "### Order-consistency as a confidence signal", "",
              f"From the position probe (`{r['position_probe_run']}`): a verdict is order-consistent if it survives swapping the answers.", "",
              "| Signal | AUROC, with ties | AUROC, no ties |", "|---|---|---|",
              f"| Stated confidence | {_ci(w['auroc'])} | {_ci(n['auroc'])} |",
              f"| Order-consistent or not | {_ci(oc['auroc'])} | {_ci(n['order_consistency']['auroc'])} |",
              f"| Confidence, halved when the verdict flips | {_ci(oc['auroc_combined'])} | "
              f"{_ci(n['order_consistency']['auroc_combined'])} |", "",
              f"Order-consistent verdicts match {100 * oc['accuracy_consistent']:.1f}% of votes with ties "
              f"({100 * n['order_consistency']['accuracy_consistent']:.1f}% without); order-dependent ones "
              f"{100 * oc['accuracy_flipped']:.1f}% ({100 * n['order_consistency']['accuracy_flipped']:.1f}%)."]
    L += ["", "### Reliability bins (with ties)", "", "| Confidence | Vote pairs | Mean confidence | Accuracy |",
          "|---|---:|---:|---:|"]
    for b in w["bins"]:
        if b["n"]:
            L.append(f"| {b['lo']:.1f}–{b['hi']:.1f} | {b['n']} | {b['mean_confidence']:.3f} | {100 * b['accuracy']:.1f}% |")
    L.append("")
    return "\n".join(L)


def _summary(r: dict) -> str:
    w = r["stats"][HEADLINE]
    return f"ECE {w['ece']['point']:.3f} | confidence {100 * w['mean_confidence']:.0f}% | accuracy {100 * w['accuracy']:.0f}%"


def _short(judge: str) -> str:
    return {"ollama:qwen3.5:9b": "Qwen 3.5 9B", "gemini:gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
            "groq:openai/gpt-oss-120b": "gpt-oss-120b (Groq)"}.get(judge, judge)


def save_calibration_report(r: dict, out_dir: str | Path = "reports") -> tuple[Path, Path, Path | None]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    md, js = out / f"calibration_{r['run_id']}.md", out / f"calibration_{r['run_id']}.json"
    md.write_text(render_calibration_markdown(r))
    js.write_text(json.dumps(r, indent=2, default=float) + "\n")
    svg = None
    if r["stats"]:
        svg = out / f"reliability_{r['run_id']}.svg"
        svg.write_text(reliability_svg([(_short(r["judge"]), r["stats"][HEADLINE]["bins"], _summary(r))],
                                       f"Reliability: {_short(r['judge'])}",
                                       f"MT-Bench expert votes, {r['split']} split, {r['n_cases']} cases, ties included"))
    return md, js, svg


def calibration_table(store: ResultStore, split: str = "test", n_boot: int = 1000, min_sample: int = 20,
                      out_dir: str | Path = "reports") -> str:
    """One row per LLM judge and case set (latest complete base run), plus one diagram per case set."""
    from arbiter.bias_report import _runs_by_kind

    cases = mtbench.load_cases()
    latest: dict[tuple, dict] = {}
    for r in _runs_by_kind(store, split):
        if r["probe_kind"] == "none" and len(r["case_key"]) >= min_sample and r["judge"].get("kind") == "llm":
            latest[(r["judge_name"], r["case_key"])] = r
    reports = sorted(((len(k), j, build_calibration_report(store, r["run_id"], cases, n_boot))
                      for (j, k), r in latest.items()), key=lambda t: (-t[0], t[1]))
    L = [f"# Calibration table: MT-Bench expert votes, {split} split", "",
         "Stated confidence against agreement with expert votes, ties included (as the confidence is defined). "
         "Compare judges only within the same case count.", "",
         "| Judge | Cases | Mean confidence | Accuracy | Overconfidence | ECE | Brier | AUROC (confidence) | AUROC (order-consistency) |",
         "|---|---:|---:|---:|---|---|---|---|---|"]
    by_size: dict[int, list] = {}
    for n, j, r in reports:
        if not r["stats"]:
            continue
        w = r["stats"][HEADLINE]
        oc = w.get("order_consistency")
        L.append(f"| `{j}` | {n} | {100 * w['mean_confidence']:.1f}% | {100 * w['accuracy']:.1f}% | {_ci(w['gap'], True, True)} | "
                 f"{_ci(w['ece'])} | {_ci(w['brier'])} | {_ci(w['auroc'])} | {_ci(oc['auroc']) if oc else 'n/a'} |")
        by_size.setdefault(n, []).append(r)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    L += [""]
    for n, rs in by_size.items():
        path = out / f"reliability_{split}_{n}cases.svg"
        path.write_text(reliability_svg([(_short(r["judge"]), r["stats"][HEADLINE]["bins"], _summary(r)) for r in rs[:3]],
                                        f"Reliability: {n} MT-Bench {split} cases",
                                        "Accuracy = share of expert votes the verdict matched, ties included"))
        L.append(f"Diagram for the {n}-case set: `{path.name}`")
    return "\n".join(L) + "\n"
