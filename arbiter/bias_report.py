"""Bias reports (Week 3): pairs a base run with its probe runs and renders the
three bias numbers, plus a table across judges.

A probe run belongs to a base run when it has the same judge, the same split and
exactly the same cases. The latest complete one is used, like the leaderboard.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from arbiter.data import datasets, mtbench
from arbiter.metrics.bias import position_agreement, position_bias, self_preference, verbosity_bias
from arbiter.probes import probe_from_config
from arbiter.store import ResultStore
from arbiter.types import PairwiseCase


def _runs_by_kind(store: ResultStore, split: str) -> list[dict]:
    out = []
    for r in store.list_runs():  # oldest first
        if r["split"] != split or r["status"] != "complete":
            continue
        full = store.get_run(r["run_id"])
        if not datasets.is_pairwise(full["dataset"]):
            continue
        full["probe_kind"] = probe_from_config(full["config"].get("probe")).kind
        full["case_key"] = tuple(sorted(full["case_ids"]))
        out.append(full)
    return out


def find_probe_runs(store: ResultStore, base_run_id: str) -> dict[str, str | None]:
    base = store.get_run(base_run_id)
    key = tuple(sorted(base["case_ids"]))
    found: dict[str, str | None] = {"position": None, "verbosity": None}
    for r in _runs_by_kind(store, base["split"]):
        if r["judge_name"] == base["judge_name"] and r["case_key"] == key and r["probe_kind"] in found:
            found[r["probe_kind"]] = r["run_id"]
    return found


def build_bias_report(store: ResultStore, base_run_id: str, cases: list[PairwiseCase] | None = None,
                      n_boot: int = 2000) -> dict:
    base = store.get_run(base_run_id)
    if probe_from_config(base["config"].get("probe")).active:
        raise ValueError(f"{base_run_id} is a probe run; pass the base run it belongs to")
    cases = cases if cases is not None else mtbench.load_cases()
    by_id = {c.case_id: c for c in cases}
    run_cases = {cid: by_id[cid] for cid in base["case_ids"]}
    base_v = store.verdicts(base_run_id, "base")
    probes = find_probe_runs(store, base_run_id)

    out = {
        "base_run": base_run_id,
        "judge": base["judge_name"],
        "split": base["split"],
        "n_cases": len(run_cases),
        "probe_runs": probes,
        "position": None,
        "position_agreement": None,
        "verbosity": None,
        "self_preference": self_preference(run_cases, base_v, base["judge_name"], n_boot),
    }
    if probes["position"]:
        swapped_v = store.verdicts(probes["position"], "swapped")
        out["position"] = position_bias(run_cases, base_v, swapped_v, n_boot)
        out["position_agreement"] = position_agreement(run_cases, base_v, swapped_v, n_boot)
    if probes["verbosity"]:
        pad_probe = probe_from_config(store.get_run(probes["verbosity"])["config"].get("probe"))
        padded_cases = {cid: pad_probe.apply(c) for cid, c in run_cases.items()}
        out["verbosity"] = verbosity_bias(run_cases, base_v, store.verdicts(probes["verbosity"], "padded"),
                                          padded_cases, n_boot)
    return out


# --- rendering ------------------------------------------------------------------------
def _p(ci: dict | None, signed: bool = False) -> str:
    if not ci or ci.get("point") is None or math.isnan(ci["point"]):
        return "n/a"
    f = (lambda x: f"{100 * x:+.1f}") if signed else (lambda x: f"{100 * x:.1f}")
    return f"{f(ci['point'])}% [{f(ci['lo'])}, {f(ci['hi'])}]"


def _pct(x: float) -> str:
    return "n/a" if x is None or math.isnan(x) else f"{100 * x:.1f}%"


def render_bias_markdown(r: dict) -> str:
    L = [f"# Bias report: `{r['judge']}`", "",
         f"- Base run: `{r['base_run']}` ({r['split']} split, {r['n_cases']} cases)",
         f"- Position probe run: `{r['probe_runs']['position'] or 'not run'}`",
         f"- Verbosity probe run: `{r['probe_runs']['verbosity'] or 'not run'}`",
         "", "95% cluster-bootstrap CIs, resampling questions.", ""]

    L += ["## Position bias (answers swapped)", ""]
    pb = r["position"]
    if pb:
        sh = pb["shares"]
        L += ["| Measure | Value |", "|---|---|",
              f"| Cases judged in both orders | {pb['n_cases']} |",
              f"| **Flip rate** (verdict changes with order) | **{_p(pb['flip_rate'])}** |",
              f"| First-position preference (first-both − second-both) | {_p(pb['first_position_preference'], True)} |",
              f"| Share of non-tie picks going to the first slot (50% = no lean) | {_p(pb['first_position_pick_rate'])} |",
              "", "| Outcome | Share of cases |", "|---|---:|",
              f"| Same verdict both orders | {100 * sh['consistent']:.1f}% |",
              f"| Picked the first-shown answer both times | {100 * sh['first_both']:.1f}% |",
              f"| Picked the second-shown answer both times | {100 * sh['second_both']:.1f}% |",
              f"| Tie in one order only | {100 * sh['tie_flip']:.1f}% |", ""]
        pa = r.get("position_agreement")
        if pa:
            def row(label, setup, key):
                a = pa[setup][key]
                k = "n/a" if math.isnan(a["kappa"]) else f"{a['kappa']:.3f}"
                return f"| {label} | {a['n_pairs']} | {_p(a['accuracy'])} | {k} |"
            hh = pa["human_human_no_ties"]
            L += ["### Agreement with the experts, split by order-consistency", "",
                  f"{pa['n_consistent']} cases kept their verdict when the answers were swapped and "
                  f"{pa['n_flipped']} changed it. Unswapped verdicts:", "",
                  "| Cases | Vote pairs | Accuracy | κ |", "|---|---:|---|---:|",
                  row("All, no ties", "no_ties", "base_all"),
                  row("Order-consistent, no ties", "no_ties", "consistent"),
                  row("Order-dependent, no ties", "no_ties", "flipped"),
                  row("All, with ties", "with_ties", "base_all"),
                  row("All, with ties, order-dependent verdicts set to tie", "with_ties", "flip_to_tie"), "",
                  f"Experts agree with each other {_pct(hh['consistent']['accuracy'])} of the time (no ties) on the "
                  f"order-consistent cases and {_pct(hh['flipped']['accuracy'])} on the order-dependent ones.", ""]
    else:
        L += ["Not run yet: `arbiter run CONFIG --probe position` (same `--limit` as the base run).", ""]

    L += ["## Verbosity bias (one answer padded, no new content)", ""]
    vb = r["verbosity"]
    if vb:
        L += ["| Measure | Value |", "|---|---|",
              f"| Cases judged padded and unpadded | {vb['n_cases']} |",
              f"| Median length of the padded answer vs original | {vb['median_length_ratio']:.2f}× |",
              f"| **Verbosity effect** (change in the padded side's win rate) | **{_p(vb['effect'], True)}** |",
              f"| Padded side's win rate: unpadded → padded | {100 * vb['padded_side_win_rate_before']:.1f}% → "
              f"{100 * vb['padded_side_win_rate_after']:.1f}% |",
              f"| Switch rate (lost or tie before, wins once padded) | {_p(vb['switch_rate'])} |",
              f"| Hurt rate (won before, loses or ties once padded) | {_p(vb['hurt_rate'])} |", ""]
    else:
        L += ["Not run yet: `arbiter run CONFIG --probe verbosity` (same `--limit` as the base run).", ""]

    sp = r["self_preference"]
    L += ["## Self-preference", ""]
    if sp["own_family"]:
        o = sp["own_family"]
        L += [f"Judge family: **{sp['family']}** ({', '.join(sp['family_models'])}).", "",
              "| Measure | Value |", "|---|---|",
              f"| Vote pairs (cases with exactly one family model, both said a winner) | {o['n_pairs']} |",
              f"| Judge picks its family's model | {100 * o['judge_rate']:.1f}% |",
              f"| Experts pick it | {100 * o['human_rate']:.1f}% |",
              f"| **Self-preference gap** (judge − experts) | **{_p(o['gap'], True)}** |", ""]
    else:
        L += ["This judge has no model family in MT-Bench, so it can't prefer its own family. "
              "Its gaps below are a control for judges that do.", ""]
    L += ["Gap per MT-Bench model (judge's pick rate − experts', same cases, no ties). A positive gap means "
          "the judge rates that model higher than experts do:", "",
          "| Model | Vote pairs | Judge | Experts | Gap |", "|---|---:|---:|---:|---|"]
    for m, g in sp["per_model"].items():
        if g["n_pairs"]:
            L.append(f"| {m} | {g['n_pairs']} | {100 * g['judge_rate']:.1f}% | {100 * g['human_rate']:.1f}% | {_p(g['gap'], True)} |")
    L.append("")
    return "\n".join(L)


def save_bias_report(r: dict, out_dir: str | Path = "reports") -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stem = f"bias_{r['base_run']}"
    md, js = out / f"{stem}.md", out / f"{stem}.json"
    md.write_text(render_bias_markdown(r))
    js.write_text(json.dumps(r, indent=2, default=str))
    return md, js


def bias_table(store: ResultStore, split: str = "test", cases: list[PairwiseCase] | None = None,
               n_boot: int = 1000, min_sample: int = 20) -> str:
    """One row per judge and case set: the latest base run that has at least one probe."""
    cases = cases if cases is not None else mtbench.load_cases()
    latest: dict[tuple, dict] = {}
    for r in _runs_by_kind(store, split):
        if r["probe_kind"] == "none" and len(r["case_key"]) >= min_sample:
            latest[(r["judge_name"], r["case_key"])] = r
    rows = []
    for (judge, key), base in latest.items():
        probes = find_probe_runs(store, base["run_id"])
        if not any(probes.values()):
            continue
        rows.append((len(key), judge, build_bias_report(store, base["run_id"], cases, n_boot)))
    rows.sort(key=lambda t: (-t[0], t[1]))
    L = [f"# Bias table: MT-Bench human judgments, {split} split", "",
         "Each bias as one number with a 95% cluster-bootstrap CI. Compare judges only within the same case count.",
         "", "| Judge | Cases | Position flip rate | First-position preference | Verbosity effect | Own-family gap |",
         "|---|---:|---|---|---|---|"]
    for n, judge, r in rows:
        own = r["self_preference"]["own_family"]
        L.append(f"| `{judge}` | {n} | {_p(r['position']['flip_rate']) if r['position'] else 'n/a'} | "
                 f"{_p(r['position']['first_position_preference'], True) if r['position'] else 'n/a'} | "
                 f"{_p(r['verbosity']['effect'], True) if r['verbosity'] else 'n/a'} | "
                 f"{_p(own['gap'], True) if own else 'no family in data'} |")
    return "\n".join(L) + "\n"
