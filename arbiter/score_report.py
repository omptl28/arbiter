"""Reports for the score modes (Week 4): pointwise and reference-based grading.

build_score_report   one run: coverage, score histogram, and agreement with the
                     ground truth its dataset has (human 0-4 ratings for
                     HelpSteer2; expert pairwise votes for MT-Bench)
modes_table          for each judge, pairwise vs single-answer vs reference-based
                     grading on the same MT-Bench cases and votes
"""

from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

import numpy as np

from arbiter import templates
from arbiter.data import datasets, mtbench, scoresets
from arbiter.metrics import scores as sm
from arbiter.metrics.agreement import human_human_pairs, judge_human_pairs
from arbiter.store import ResultStore

HELPSTEER_SCALE = (0, 4)


def _template_scale(run: dict) -> tuple[int, int] | None:
    ref = run["judge"].get("template")
    if not ref:
        return None
    t = templates.load(ref, check_lock=False)
    return (t.scale_min, t.scale_max) if t.criteria else None


def _pair_cases_for(run: dict) -> list:
    """The MT-Bench pairwise cases whose two answers are both in this run."""
    in_run = set(run["case_ids"])
    out = []
    for c in mtbench.load_cases(split=run["split"]):
        if (sm.answer_key(c.question_id, c.turn, c.model_a) in in_run
                and sm.answer_key(c.question_id, c.turn, c.model_b) in in_run):
            out.append(c)
    return out


def build_score_report(store: ResultStore, run_id: str, n_boot: int = 2000) -> dict:
    from arbiter.report import agreement_stats  # pairwise agreement, reused for derived verdicts

    run = store.get_run(run_id)
    ds = run["dataset"]
    if datasets.is_pairwise(ds):
        raise ValueError(f"{run_id} is a pairwise run; use `arbiter report`")
    verdicts = store.verdicts(run_id)
    statuses = Counter(v.status for v in verdicts)
    ok = [v for v in verdicts if v.status == "ok"]
    fresh = [v.latency_s for v in verdicts if not v.cached and v.latency_s > 0]
    out = {
        "run_id": run_id, "name": run["name"], "judge": run["judge_name"], "judge_settings": run["judge"],
        "dataset": ds, "mode": datasets.mode_of(ds), "split": run["split"], "status": run["status"],
        "created_at": run["created_at"], "fingerprint": run["fingerprint"],
        "coverage": {"cases_in_run": len(run["case_ids"]), "scored": len(ok), "statuses": dict(statuses)},
        "score_distribution": sm.score_distribution(verdicts),
        "cost": {"marginal_cost_usd": round(sum(v.marginal_cost_usd for v in verdicts), 6),
                 "input_tokens": sum(v.input_tokens for v in verdicts),
                 "output_tokens": sum(v.output_tokens for v in verdicts),
                 "cached_share": sum(v.cached for v in verdicts) / max(1, len(verdicts))},
        "latency": {"fresh_calls": len(fresh), "p50_s": float(np.percentile(fresh, 50)) if fresh else None,
                    "p95_s": float(np.percentile(fresh, 95)) if fresh else None},
    }
    scale = _template_scale(run)
    if ds == "helpsteer2":
        cases = {c.case_id: c for c in scoresets.load_helpsteer2("all")}
        same = HELPSTEER_SCALE if scale == HELPSTEER_SCALE else None
        out["criteria"] = {c: sm.score_agreement(cases, verdicts, c, same, n_boot) for c in scoresets.HELPSTEER2_CRITERIA}
        out["within_prompt_pairs"] = {c: sm.within_prompt_pairs(cases, verdicts, c, n_boot)
                                      for c in ("helpfulness", "correctness")}
        out["same_scale"] = same is not None
    else:
        pair_cases = _pair_cases_for(run)
        derived = sm.derived_verdicts(pair_cases, verdicts)
        by_id = {c.case_id: c for c in pair_cases}
        scored = [by_id[v.case_id] for v in derived]
        out["pairwise_cases"] = len(pair_cases)
        out["derived_scored"] = len(derived)
        out["derived_tie_share"] = sum(v.verdict == "tie" for v in derived) / max(1, len(derived))
        out["agreement"] = agreement_stats(judge_human_pairs(by_id, derived), n_boot)
        out["human_ceiling"] = agreement_stats(human_human_pairs(scored), n_boot)
        out["win_rate_correlation"] = sm.win_rate_correlation(pair_cases, verdicts, n_boot=n_boot)
        if ds == "mtbench_reference":
            ref_src = Counter(c.reference_source for c in scoresets.load_mtbench_single(run["split"], True)
                              if c.case_id in set(run["case_ids"]))
            out["reference_sources"] = dict(ref_src)
    return out


# --- rendering ---------------------------------------------------------------------
def _ci(c: dict | None, pct: bool = False) -> str:
    if not c or c.get("point") is None or (isinstance(c["point"], float) and math.isnan(c["point"])):
        return "n/a"
    if pct:
        return f"{100 * c['point']:.1f}% [{100 * c['lo']:.1f}, {100 * c['hi']:.1f}]"
    return f"{c['point']:.3f} [{c['lo']:.3f}, {c['hi']:.3f}]"


def render_score_markdown(r: dict) -> str:
    s = r["judge_settings"]
    L = [f"# Arbiter score report: {r['name']}", "",
         f"- Run: `{r['run_id']}` ({r['status']}, {r['created_at']})",
         f"- Judge: `{r['judge']}`" + (f", template `{s['template']}` (hash `{s['template_hash'][:12]}`)"
                                       if "template" in s else ""),
         f"- Mode: **{r['mode']}**; data `{r['dataset']}`, split `{r['split']}`",
         f"- Scored {r['coverage']['scored']} of {r['coverage']['cases_in_run']} answers; "
         f"statuses {json.dumps(r['coverage']['statuses'])}", "",
         "95% cluster-bootstrap CIs, resampling "
         + ("prompts." if r["dataset"] == "helpsteer2" else "questions."), ""]
    if r["dataset"] == "helpsteer2":
        L += ["## Agreement with human ratings (HelpSteer2, 0-4)", "",
              "| Criterion | Answers | Spearman ρ | Kendall τ-b | Pearson r | QWK | Exact | Within 1 | Judge mean | Human mean |",
              "|---|---:|---|---|---|---|---|---|---:|---:|"]
        for c, a in r["criteria"].items():
            L.append(f"| {c} | {a['n']} | {_ci(a['spearman'])} | {_ci(a['kendall'])} | {_ci(a['pearson'])} | "
                     f"{_ci(a.get('qwk'))} | {_ci(a.get('exact'), True)} | {_ci(a.get('within_1'), True)} | "
                     f"{a['judge_mean']:.2f} | {a['human_mean']:.2f} |")
        if not r["same_scale"]:
            L += ["", "This judge doesn't score on the 0-4 scale, so only the rank measures apply."]
        L += ["", "## Within-prompt pairs", "",
              "Each prompt has two responses. Where people rated them differently, does the judge's score order them the same way?",
              "", "| Criterion | Pairs | Judge tie share | Accuracy, judge ties dropped | Accuracy, a tie counts half |",
              "|---|---:|---:|---|---|"]
        for c, w in r["within_prompt_pairs"].items():
            L.append(f"| {c} | {w['n_pairs']} | {100 * w['judge_tie_share']:.1f}% | {_ci(w['accuracy_no_ties'], True)} | "
                     f"{_ci(w['accuracy_ties_half'], True)} |")
    else:
        a, h = r["agreement"], r["human_ceiling"]
        L += ["## Agreement with expert pairwise votes (MT-Bench)", "",
              f"Each answer is scored on its own; on each of the {r['derived_scored']} pairs, the higher score "
              f"is the verdict (equal scores = tie, {100 * r['derived_tie_share']:.1f}% of pairs).", "",
              "| Setup | Vote pairs | Accuracy | κ | Human-human accuracy |", "|---|---:|---|---|---|"]
        for setup in ("no_ties", "with_ties"):
            L.append(f"| {setup.replace('_', ' ')} | {a[setup]['n_pairs']} | {_ci(a[setup]['accuracy'], True)} | "
                     f"{_ci(a[setup]['kappa'])} | {_ci(h[setup]['accuracy'], True)} |")
        w = r["win_rate_correlation"]
        L += ["", f"Spearman ρ between each answer's score and its expert win rate: {_ci(w['spearman'])} "
              f"({w['n_answers']} answers)."]
        if r.get("reference_sources"):
            L += ["", "Gold answers: " + ", ".join(f"{n} {k}-written" for k, n in sorted(r["reference_sources"].items())) + "."]
    L += ["", "## Score histogram", ""]
    for crit, d in r["score_distribution"].items():
        if len(d) > 15:  # raw lengths or random numbers: not a scale
            continue
        L.append(f"- {crit}: " + ", ".join(f"{k}: {n}" for k, n in d.items()))
    lat = r["latency"]
    L += ["", "## Cost and latency", "",
          f"- Spent by this run: ${r['cost']['marginal_cost_usd']:.4f}; served from cache: {100 * r['cost']['cached_share']:.1f}%",
          f"- Tokens: {r['cost']['input_tokens']:,} in, {r['cost']['output_tokens']:,} out",
          f"- Fresh calls: {lat['fresh_calls']}, p50 " + (f"{lat['p50_s']:.2f}s" if lat["p50_s"] else "n/a"), ""]
    return "\n".join(L)


def save_score_report(r: dict, out_dir: str | Path = "reports") -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    md, js = out / f"{r['run_id']}.md", out / f"{r['run_id']}.json"
    md.write_text(render_score_markdown(r))
    js.write_text(json.dumps(r, indent=2, default=float) + "\n")
    return md, js


# --- modes side by side ------------------------------------------------------------
MODE_NAMES = {"pairwise": "pairwise", "single": "single answer (1-10)", "reference": "reference-based (1-10)"}


def _mode_runs(store: ResultStore, split: str) -> dict[str, dict[str, list[dict]]]:
    """judge -> mode -> complete base runs on MT-Bench (oldest first). Mode = the template's id."""
    from arbiter.probes import probe_from_config

    out: dict[str, dict[str, list[dict]]] = {}
    for r in store.list_runs():
        if r["split"] != split or r["status"] != "complete":
            continue
        full = store.get_run(r["run_id"])
        ref = full["judge"].get("template", "")
        mode = ref.split("@")[0]
        if mode not in MODE_NAMES or full["dataset"] == "helpsteer2":
            continue
        if probe_from_config(full["config"].get("probe")).active:
            continue
        out.setdefault(full["judge_name"], {}).setdefault(mode, []).append(full)
    return out


def _pair_verdicts(store: ResultStore, run: dict, pair_cases: dict) -> dict[str, object]:
    v = store.verdicts(run["run_id"])
    if run["dataset"] == mtbench.DATASET_NAME:
        return {x.case_id: x for x in v if x.status == "ok" and x.case_id in pair_cases}
    return {x.case_id: x for x in sm.derived_verdicts(list(pair_cases.values()), v)}


def _merged(store: ResultStore, runs: list[dict], pair_cases: dict) -> dict[str, object]:
    """Verdicts of every run of one judge and mode; a later run wins on a shared case (same template, so the same answer)."""
    out: dict[str, object] = {}
    for r in runs:
        out.update(_pair_verdicts(store, r, pair_cases))
    return out


def modes_table(store: ResultStore, split: str = "test", n_boot: int = 1000) -> str:
    """Pairwise vs single-answer vs reference-based grading, on the same MT-Bench pairs and votes.

    A score mode's verdict on a pair is the comparison of the two answers' scores
    (equal = tie). Block 1: each judge on the largest set of pairs all its modes
    covered. Block 2: the pairs every judge and every mode covered, so judges can
    be compared with each other too.
    """
    from arbiter.report import agreement_stats

    pair_cases = {c.case_id: c for c in mtbench.load_cases(split=split)}
    ref_qids = {c.group_id for c in scoresets.load_mtbench_single(split, True)}
    runs = _mode_runs(store, split)
    per_judge = {j: {m: _merged(store, rs, pair_cases) for m, rs in modes.items()} for j, modes in runs.items()}
    longer = None  # the full-split "prefer longer" pairwise baseline, as a reference row
    for r in store.list_runs():
        if r["judge_name"] == "baseline:longer" and r["status"] == "complete" and r["split"] == split:
            full = store.get_run(r["run_id"])
            probe_kind = (full["config"].get("probe") or {}).get("kind", "none")
            if full["dataset"] == mtbench.DATASET_NAME and not full["config"]["dataset"].get("limit") and probe_kind == "none":
                longer = _pair_verdicts(store, full, pair_cases)

    def context(ids):
        sub = {c: pair_cases[c] for c in ids}
        out = []
        if longer and all(c in longer for c in ids):
            a = agreement_stats(judge_human_pairs(sub, [longer[c] for c in ids]), n_boot)
            out.append(f"| baseline: prefer longer | pairwise | {len(ids)} | {_ci(a['no_ties']['accuracy'], True)} | "
                       f"{_ci(a['no_ties']['kappa'])} | {_ci(a['with_ties']['accuracy'], True)} | |")
        h = agreement_stats(human_human_pairs(list(sub.values())), n_boot)
        out.append(f"| expert vs expert (ceiling) | | {len(ids)} | {_ci(h['no_ties']['accuracy'], True)} | "
                   f"{_ci(h['no_ties']['kappa'])} | {_ci(h['with_ties']['accuracy'], True)} | |")
        return out

    def rows(judge, verdicts_by_mode, ids):
        sub = {c: pair_cases[c] for c in ids}
        out = []
        for m in MODE_NAMES:
            if m not in verdicts_by_mode:
                continue
            vs = [verdicts_by_mode[m][c] for c in ids]
            a = agreement_stats(judge_human_pairs(sub, vs), n_boot)
            ties = sum(x.verdict == "tie" for x in vs) / max(1, len(vs))
            out.append(f"| `{judge}` | {MODE_NAMES[m]} | {len(ids)} | {_ci(a['no_ties']['accuracy'], True)} | "
                       f"{_ci(a['no_ties']['kappa'])} | {_ci(a['with_ties']['accuracy'], True)} | {100 * ties:.1f}% |")
        return out

    head = ["| Judge | Mode | Pairs | Accuracy, no ties | κ, no ties | Accuracy, with ties | Judge ties |",
            "|---|---|---:|---|---|---|---:|"]
    min_pairs = 30  # fewer pairs than this can't separate the modes; such comparisons are left out

    def common_ids(vm: dict, keep) -> list[str]:
        return sorted(c for c in set.intersection(*(set(d) for d in vm.values())) if keep(pair_cases[c]))

    def best_set(verdicts_by_mode: dict, modes, keep) -> tuple[dict, list[str]]:
        """All the judge's modes if they share enough pairs, else only its score modes (usually far more pairs)."""
        vm = {m: verdicts_by_mode[m] for m in modes if m in verdicts_by_mode}
        if len(vm) < 2:
            return {}, []
        ids = common_ids(vm, keep)
        score_only = {m: d for m, d in vm.items() if m != "pairwise"}
        if len(ids) < min_pairs and len(score_only) >= 2:
            vm, ids = score_only, common_ids(score_only, keep)
        return (vm, ids) if len(ids) >= min_pairs else ({}, [])

    L = [f"# Judging modes compared: MT-Bench expert votes, {split} split", "",
         "A score mode's verdict on a pair is the comparison of the two answers' scores (equal = tie). "
         "Within a group of rows, every mode uses the same pairs and votes. 95% cluster-bootstrap CIs. "
         f"Comparisons on fewer than {min_pairs} pairs are left out; when a judge's pairwise run covers too few of "
         "its score-mode pairs, its score modes are compared without it.", ""]
    for title, keep, modes in (("All test pairs: pairwise vs single answer", lambda c: True, ("pairwise", "single")),
                               ("Math, reasoning and coding pairs (gold answers exist): all three modes",
                                lambda c: c.question_id in ref_qids, ("pairwise", "single", "reference"))):
        L += [f"## {title}", "", "### Each judge on its own largest common set", ""] + head
        chosen = {}
        for judge in sorted(per_judge):
            vm, ids = best_set(per_judge[judge], modes, keep)
            if ids:
                chosen[judge] = vm
                L += rows(judge, vm, ids) + context(ids)
        L.append("")
        # Judges side by side: the modes every chosen judge has, on the pairs all of them covered
        if len(chosen) > 1:
            shared_modes = [m for m in modes if all(m in vm for vm in chosen.values())]
            if len(shared_modes) >= 1:
                ids = sorted(c for c in set.intersection(*(set(vm[m]) for vm in chosen.values() for m in shared_modes))
                             if keep(pair_cases[c]))
                if len(ids) >= min_pairs:
                    L += ["### Same pairs for every judge", ""] + head
                    for j, vm in chosen.items():
                        L += rows(j, {m: vm[m] for m in shared_modes}, ids)
                    L += context(ids) + [""]
    diffs = paired_mode_differences(store, split, n_boot=max(n_boot, 2000))
    if diffs:
        L += ["## Paired differences between modes", "",
              "Same pairs and the same expert votes for both modes, ties included; cluster bootstrap over questions.", "",
              "| Judge | Comparison | Pairs | Pairs from | Difference (points) |", "|---|---|---:|---|---|"]
        for d in diffs:
            c = d["difference"]
            L.append(f"| `{d['judge']}` | {MODE_NAMES[d['a']]} − {MODE_NAMES[d['b']]} | {d['n_pairs']} | {d['subset']} | "
                     f"{100 * c['point']:+.1f} [{100 * c['lo']:+.1f}, {100 * c['hi']:+.1f}] |")
        L.append("")
    return "\n".join(L)


def paired_mode_differences(store: ResultStore, split: str = "test", n_boot: int = 2000, min_pairs: int = 30) -> list[dict]:
    """Accuracy of mode a minus mode b for one judge, on the pairs both covered, ties included."""
    from arbiter.metrics.panel import paired_difference

    pair_cases = {c.case_id: c for c in mtbench.load_cases(split=split)}
    ref_qids = {c.group_id for c in scoresets.load_mtbench_single(split, True)}
    runs = _mode_runs(store, split)
    out = []
    plan = [("reference", "pairwise", True), ("reference", "single", True), ("single", "pairwise", True),
            ("single", "pairwise", False)]
    for judge in sorted(runs):
        vm = {m: _merged(store, rs, pair_cases) for m, rs in runs[judge].items()}
        for a, b, ref_only in plan:
            if a not in vm or b not in vm:
                continue
            ids = sorted(c for c in vm[a].keys() & vm[b].keys()
                         if not ref_only or pair_cases[c].question_id in ref_qids)
            if len(ids) < min_pairs:
                continue
            out.append({"judge": judge, "a": a, "b": b, "n_pairs": len(ids),
                        "subset": "math, reasoning, coding" if ref_only else "all test pairs",
                        "difference": paired_difference(pair_cases, vm[a], vm[b], ids, "with_ties", n_boot)})
    return out
