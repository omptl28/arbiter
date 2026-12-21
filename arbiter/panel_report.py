"""Panel vs best single judge, with cost and latency (Week 5).

`arbiter panel` writes reports/panel_<split>.md|json and reports/frontier_<split>.svg.

The bar for a panel is the best single judge **chosen on the same cases**. That
choice is made after seeing the results, which flatters the single judge, so a
panel that clears it has cleared a high bar.
"""

from __future__ import annotations

import json
import math
from itertools import combinations
from pathlib import Path

import numpy as np

from arbiter import costs, pricing
from arbiter.bias_report import _runs_by_kind
from arbiter.data import mtbench, scoresets
from arbiter.metrics import panel as pm
from arbiter.metrics import scores as sm
from arbiter.metrics.agreement import judge_human_pairs
from arbiter.metrics.bootstrap import cluster_bootstrap
from arbiter.probes import flip_label
from arbiter.store import ResultStore
from arbiter.types import Verdict

SHORT = {"ollama:qwen3.5:9b": "Qwen", "gemini:gemini-3.5-flash-lite": "Gemini", "groq:openai/gpt-oss-120b": "Groq"}


def short(j: str) -> str:
    return SHORT.get(j, j)


# ---------------------------------------------------------------- collecting verdicts

def _llm_pairwise_runs(store: ResultStore, split: str) -> dict[str, list[dict]]:
    """judge -> complete base pairwise runs (oldest first)."""
    from arbiter.score_report import _mode_runs

    return {j: m["pairwise"] for j, m in _mode_runs(store, split).items() if "pairwise" in m}


def members_pairwise(store: ResultStore, split: str, pair_cases: dict) -> tuple[dict[str, dict[str, Verdict]], dict]:
    from arbiter.score_report import _merged

    runs = _llm_pairwise_runs(store, split)
    members = {j: {c: v for c, v in _merged(store, rs, pair_cases).items() if v.status == "ok" and v.verdict}
               for j, rs in runs.items()}
    return members, runs


def swapped_mapped(store: ResultStore, judge: str, split: str) -> dict[str, Verdict]:
    """The judge's position-probe verdicts, mapped back to the original order (largest probe run wins)."""
    best = None
    for r in _runs_by_kind(store, split):
        if r["judge_name"] == judge and r["probe_kind"] == "position":
            if best is None or len(r["case_key"]) > len(best["case_key"]):
                best = r
    if not best:
        return {}
    out = {}
    for v in store.verdicts(best["run_id"], "swapped"):
        if v.status == "ok" and v.verdict:
            out[v.case_id] = Verdict(case_id=v.case_id, verdict=flip_label(v.verdict), confidence=v.confidence,
                                     input_tokens=v.input_tokens, output_tokens=v.output_tokens,
                                     latency_s=v.latency_s, cached=v.cached)
    return out


# ---------------------------------------------------------------- formatting

def _ci(c: dict | None, pct: bool = True, signed: bool = False) -> str:
    if not c or c.get("point") is None or (isinstance(c["point"], float) and math.isnan(c["point"])):
        return "n/a"
    s = (lambda x: f"{100 * x:+.1f}") if signed else (lambda x: f"{100 * x:.1f}")
    if not pct:
        s = lambda x: f"{x:+.3f}" if signed else f"{x:.3f}"  # noqa: E731
    return f"{s(c['point'])}{'%' if pct and not signed else ''} [{s(c['lo'])}, {s(c['hi'])}]"


def _usd(x: float | None) -> str:
    return "n/a" if x is None else "$0" if x == 0 else f"${x:.3f}" if x < 1 else f"${x:,.2f}"


# ---------------------------------------------------------------- the report

def build_panel_report(store: ResultStore, split: str = "test", n_boot: int = 2000) -> dict:
    from arbiter.report import agreement_stats

    pair_cases = {c.case_id: c for c in mtbench.load_cases(split=split)}
    members, runs = members_pairwise(store, split, pair_cases)
    judges = sorted(members, key=short)
    lat = {j: costs.fresh_latencies(store, [r["run_id"] for r in runs[j]]) for j in judges}
    common = sorted(set.intersection(*(set(members[j]) for j in judges))) if judges else []

    def entry(name: str, kind: str, mem: list[str], verdicts: dict[str, Verdict], ids: list[str],
              token_sources: list[tuple[str, dict[str, Verdict]]], lat_sources: list[dict[str, float]]) -> dict:
        a = agreement_stats(judge_human_pairs({c: pair_cases[c] for c in ids}, [verdicts[c] for c in ids]), n_boot)
        usd = 0.0
        for judge, vs in token_sources:  # a panel costs the sum of its members' calls
            c = costs.judgment_costs(judge, [vs[i] for i in ids])
            usd = None if (usd is None or c["list_usd_per_1k"] is None) else usd + c["list_usd_per_1k"]
        per_case = [max(src[c] for src in lat_sources) for c in ids if all(c in src for src in lat_sources)]
        return {
            "name": name, "kind": kind, "members": mem, "n_cases": len(ids),
            "with_ties": pm.accuracy_ci(pair_cases, verdicts, ids, "with_ties", n_boot),
            "expert_decided": pm.accuracy_ci(pair_cases, verdicts, ids, "expert_decided", n_boot),
            "kappa_with_ties": a["with_ties"]["kappa"], "no_ties_week2": a["no_ties"]["accuracy"],
            "judge_tie_share": sum(verdicts[c].verdict == "tie" for c in ids) / max(1, len(ids)),
            "list_usd_per_1k": usd, "calls_per_case": len(token_sources),
            "latency": costs.latency_stats(per_case),
        }

    rows, verdict_sets = [], {}
    for j in judges:
        rows.append(entry(short(j), "single", [j], members[j], common, [(j, members[j])], [lat[j]]))
        verdict_sets[short(j)] = members[j]
    for rule in pm.RULES:
        for k in range(len(judges), 1, -1):
            for combo in combinations(judges, k):
                if rule == "confidence" and k != len(judges):
                    continue  # the weighted vote only matters for the full panel
                name = (" + ".join(short(j) for j in combo)) + (" (confidence-weighted)" if rule == "confidence" else "")
                pv = pm.panel_verdicts({j: members[j] for j in combo}, common, rule)
                verdict_sets[name] = pv
                rows.append(entry(name, f"panel-{rule}", list(combo), pv, common,
                                  [(j, members[j]) for j in combo], [lat[j] for j in combo]))

    singles = [r for r in rows if r["kind"] == "single"]
    best = max(singles, key=lambda r: r["with_ties"]["point"]) if singles else None
    for r in rows:
        if best and r is not best:
            r["vs_best"] = {s: pm.paired_difference(pair_cases, verdict_sets[r["name"]], verdict_sets[best["name"]],
                                                    common, s, n_boot) for s in pm.SCORINGS}
    full3 = " + ".join(short(j) for j in judges)
    unan = pm.unanimity(pair_cases, verdict_sets[full3], common, n_boot) if len(judges) >= 3 else None

    # A judge with itself in both answer orders (Week 3's swap probe), on every case it covers
    self_panels = []
    for j in judges:
        sw = swapped_mapped(store, j, split)
        ids = sorted(c for c in members[j].keys() & sw.keys())
        if len(ids) < 30:
            continue
        two = pm.two_order_verdicts({c: members[j][c] for c in ids}, {c: sw[c] for c in ids})
        lat_sw = {c: v.latency_s for c, v in sw.items() if not v.cached and v.latency_s > 0}
        self_panels.append({
            "judge": j, "n_cases": len(ids),
            "single": entry(short(j), "single", [j], members[j], ids, [(j, members[j])], [lat[j]]),
            "two_orders": entry(f"{short(j)}, both orders", "two-order", [j, j], two, ids,
                                [(j, members[j]), (j, sw)], [lat[j], lat_sw]),
            "diff": {s: pm.paired_difference(pair_cases, two, members[j], ids, s, n_boot) for s in pm.SCORINGS},
        })

    return {"split": split, "judges": judges, "n_common": len(common), "rows": rows,
            "best_single": best["name"] if best else None, "unanimity": unan, "self_panels": self_panels,
            "score_panels": score_panels(store, split, n_boot),
            "prices": {"as_of": pricing.LIST_PRICE_AS_OF, "table": pricing.LIST_PRICES},
            "spend": costs.spend_summary(store)}


# ---------------------------------------------------------------- score panels (mean of scores)

def _score_runs(store: ResultStore, split: str, datasets: tuple[str, ...], template: str) -> dict[str, dict[str, Verdict]]:
    """judge -> answer id -> ok scored verdict, over complete runs of this template on any of `datasets`."""
    out: dict[str, dict[str, Verdict]] = {}
    for r in store.list_runs():
        if r["split"] != split or r["status"] != "complete":
            continue
        full = store.get_run(r["run_id"])
        if full["dataset"] not in datasets or full["judge"].get("template", "").split("@")[0] != template:
            continue
        if full["judge"].get("kind") != "llm":
            continue
        d = out.setdefault(full["judge_name"], {})
        d.update({v.case_id: v for v in store.verdicts(r["run_id"]) if v.status == "ok" and v.scores})
    return out


def _mean_scores(members: dict[str, dict[str, Verdict]], ids: list[str]) -> dict[str, Verdict]:
    out = {}
    for cid in ids:
        keys = members[next(iter(members))][cid].scores.keys()
        out[cid] = Verdict(case_id=cid, scores={k: float(np.mean([m[cid].scores[k] for m in members.values()]))
                                                 for k in keys})
    return out


def score_panels(store: ResultStore, split: str, n_boot: int) -> dict:
    res: dict = {}
    # HelpSteer2: Spearman of the mean score against the human rating, per criterion
    hs = _score_runs(store, split, ("helpsteer2",), "pointwise")
    if len(hs) >= 2:
        cases = {c.case_id: c for c in scoresets.load_helpsteer2(split)}
        ids = sorted(set.intersection(*(set(m) for m in hs.values())))
        mean = _mean_scores(hs, ids)
        crit_rows = []
        for crit in scoresets.HELPSTEER2_CRITERIA:
            h = np.array([cases[c].human[crit] for c in ids], float)
            g = np.array([cases[c].group_id for c in ids])
            vals = {short(j): np.array([sm.judge_value(m[c].scores, crit) for c in ids], float) for j, m in hs.items()}
            vals["Mean of judges"] = np.array([mean[c].scores[crit] for c in ids], float)
            rho = {k: sm.spearman(v, h) for k, v in vals.items()}
            best = max((k for k in rho if k != "Mean of judges"), key=lambda k: rho[k])
            diff = cluster_bootstrap(g, lambda i: sm.spearman(vals["Mean of judges"][i], h[i])
                                     - sm.spearman(vals[best][i], h[i]), n_boot)
            crit_rows.append({"criterion": crit, "rho": rho, "best_single": best, "mean_minus_best": diff})
        res["helpsteer2"] = {"n": len(ids), "judges": [short(j) for j in hs], "criteria": crit_rows}
    # MT-Bench reference-based: mean score per answer -> pairwise verdicts -> expert votes
    for template, label in (("reference", "mtbench_reference"), ("single", "mtbench_single")):
        # single@v1 ran on both MT-Bench score sets (Qwen on all answers, hosted judges on the gold-answer
        # questions); answer ids are the same in both, so they pool
        ms = _score_runs(store, split, ("mtbench_reference",) if template == "reference"
                         else ("mtbench_single", "mtbench_reference"), template)
        if len(ms) < 2:
            continue
        ids = sorted(set.intersection(*(set(m) for m in ms.values())))
        pc = {c.case_id: c for c in mtbench.load_cases(split=split)}
        derived = {short(j): {v.case_id: v for v in sm.derived_verdicts(list(pc.values()), [m[c] for c in ids])}
                   for j, m in ms.items()}
        derived["Mean of judges"] = {v.case_id: v for v in
                                     sm.derived_verdicts(list(pc.values()), list(_mean_scores(ms, ids).values()))}
        pids = sorted(set.intersection(*(set(d) for d in derived.values())))
        if len(pids) < 30:
            continue
        acc = {k: pm.accuracy_ci(pc, d, pids, "with_ties", n_boot) for k, d in derived.items()}
        best = max((k for k in acc if k != "Mean of judges"), key=lambda k: acc[k]["point"])
        res[label] = {"n_answers": len(ids), "n_pairs": len(pids), "accuracy_with_ties": acc, "best_single": best,
                      "mean_minus_best": pm.paired_difference(pc, derived["Mean of judges"], derived[best], pids,
                                                              "with_ties", n_boot)}
    return res


# ---------------------------------------------------------------- markdown

def render_panel_markdown(r: dict) -> str:
    L = [f"# Judge panel vs best single judge: MT-Bench expert votes, {r['split']} split", "",
         f"Members: {', '.join(f'`{j}`' for j in r['judges'])}. Every row is scored on the same "
         f"**{r['n_common']} cases** (every member gave a valid verdict) and the same expert votes. "
         "95% cluster-bootstrap CIs, resampling questions.", "",
         "- **With ties:** share of all expert votes the verdict matches (tie = tie).",
         "- **Expert-decided:** share of the votes where the expert picked a side; a judge tie counts as a miss.",
         "- **List price:** what the same tokens would cost per 1,000 judgments at the providers' paid rates. "
         "Nothing was charged: every run was free (recorded spend $0).",
         "- **Latency:** per case, the slowest member (panel members are called in parallel), fresh calls only.", "",
         "| Judge or panel | With ties | Expert-decided | κ (with ties) | Judge ties | Calls per case | List price / 1k | p50 / p95 latency |",
         "|---|---|---|---|---:|---:|---:|---|"]
    for x in r["rows"]:
        lat = x["latency"]
        lat_s = f"{lat['p50_s']:.1f} s / {lat['p95_s']:.1f} s" if lat["n_fresh"] else "n/a"
        name = f"**{x['name']}**" if x["name"] == r["best_single"] else x["name"]
        L.append(f"| {name} | {_ci(x['with_ties'])} | {_ci(x['expert_decided'])} | {_ci(x['kappa_with_ties'], pct=False)} | "
                 f"{100 * x['judge_tie_share']:.1f}% | {x['calls_per_case']} | {_usd(x['list_usd_per_1k'])} | {lat_s} |")
    L += ["", f"### Each panel minus the best single judge (**{r['best_single']}**, chosen on these same cases)", "",
          "| Panel | With ties | Expert-decided |", "|---|---|---|"]
    for x in r["rows"]:
        if "vs_best" in x:
            L.append(f"| {x['name']} | {_ci(x['vs_best']['with_ties'], signed=True)} | "
                     f"{_ci(x['vs_best']['expert_decided'], signed=True)} |")
    u = r.get("unanimity")
    if u:
        L += ["", "### When the three judges agree", "",
              f"All three gave the same verdict on {100 * u['share_unanimous']:.1f}% of cases ({u['n_unanimous']}). "
              f"Those verdicts match {_ci(u['accuracy_unanimous'])} of expert votes (with ties); the rest "
              f"{_ci(u['accuracy_split'])}. As a confidence signal, the share of judges that agree has "
              f"AUROC {u['auroc_agreement_share']:.3f}."]
    if r["self_panels"]:
        L += ["", "### One judge in both answer orders (from the Week 3 swap probe)", "",
              "Agree in both orders → that verdict; otherwise tie. Two calls per case.", "",
              "| Judge | Cases | One order, with ties | Both orders, with ties | Difference, with ties | Difference, expert-decided |",
              "|---|---:|---|---|---|---|"]
        for s in r["self_panels"]:
            L.append(f"| {short(s['judge'])} | {s['n_cases']} | {_ci(s['single']['with_ties'])} | "
                     f"{_ci(s['two_orders']['with_ties'])} | {_ci(s['diff']['with_ties'], signed=True)} | "
                     f"{_ci(s['diff']['expert_decided'], signed=True)} |")
    sp = r["score_panels"]
    if sp.get("helpsteer2"):
        h = sp["helpsteer2"]
        names = h["judges"] + ["Mean of judges"]
        L += ["", f"### Score panel: mean of the judges' rubric scores (HelpSteer2, {h['n']} responses)", "",
              "Spearman ρ against the human rating; the last column is the mean's ρ minus the best single judge's "
              "(paired, resampling prompts).", "",
              "| Criterion | " + " | ".join(names) + " | Mean − best single |", "|---|" + "---|" * (len(names) + 1)]
        for c in h["criteria"]:
            L.append(f"| {c['criterion']} | " + " | ".join(f"{c['rho'][n]:.3f}" for n in names) +
                     f" | {_ci(c['mean_minus_best'], pct=False, signed=True)} (vs {c['best_single']}) |")
    for label, title in (("mtbench_reference", "reference-based 1-10"), ("mtbench_single", "single answer 1-10")):
        m = sp.get(label)
        if not m:
            continue
        names = list(m["accuracy_with_ties"])
        L += ["", f"### Score panel on MT-Bench ({title}): mean score per answer, {m['n_answers']} answers, "
              f"{m['n_pairs']} pairs", "",
              "| " + " | ".join(names) + " | Mean − best single |", "|" + "---|" * (len(names) + 1),
              "| " + " | ".join(_ci(m["accuracy_with_ties"][n]) for n in names) +
              f" | {_ci(m['mean_minus_best'], signed=True)} (vs {m['best_single']}) |"]
    L += ["", "### Cost accounting: every judge call in the store", "",
          f"List prices as of {r['prices']['as_of']}: " +
          "; ".join(f"`{k}` ${v[0]:.2f} in / ${v[1]:.2f} out per million tokens ({v[2]})" for k, v in r["prices"]["table"].items()) +
          ". Local judges cost $0 per token.", "",
          "| Judge | Runs | Fresh calls | Input tokens | Output tokens | Recorded spend | List-price equivalent |",
          "|---|---:|---:|---:|---:|---:|---:|"]
    for j, d in sorted(r["spend"].items()):
        L.append(f"| `{j}` | {d['runs']} | {d['fresh_calls']:,} | {d['input_tokens']:,} | {d['output_tokens']:,} | "
                 f"${d['recorded_usd']:.2f} | {_usd(d['list_usd'])} |")
    L.append("")
    return "\n".join(L)


def save_panel_report(r: dict, out_dir: str | Path = "reports") -> tuple[Path, Path, Path | None]:
    from arbiter.plots import frontier_svg

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    md, js = out / f"panel_{r['split']}.md", out / f"panel_{r['split']}.json"
    md.write_text(render_panel_markdown(r))
    js.write_text(json.dumps(r, indent=2, default=float) + "\n")
    pts = [(x["name"], x["list_usd_per_1k"], x["with_ties"], x["kind"]) for x in r["rows"]
           if x["list_usd_per_1k"] is not None and x["kind"] != "panel-confidence"]
    svg = None
    if pts:
        svg = out / f"frontier_{r['split']}.svg"
        svg.write_text(frontier_svg(pts, f"Agreement vs cost: {r['n_common']} MT-Bench {r['split']} cases",
                                    "With ties; list-price equivalent per 1,000 judgments (all runs were free)"))
    return md, js, svg
