"""Turns a stored run into numbers: agreement with CIs, the human ceiling,
coverage, cost and latency. Output as a dict (saved as JSON) and Markdown."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import numpy as np

from arbiter.data import datasets, mtbench
from arbiter.metrics.agreement import (
    LABELS,
    LabelPair,
    accuracy,
    cohen_kappa,
    confusion_matrix,
    encode,
    filter_setup,
    human_human_pairs,
    judge_human_pairs,
)
from arbiter.metrics.bootstrap import cluster_bootstrap
from arbiter.probes import probe_from_config
from arbiter.store import ResultStore
from arbiter.types import PairwiseCase

SETUPS = ("with_ties", "no_ties")


def agreement_stats(pairs: list[LabelPair], n_boot: int = 2000, seed: int = 0) -> dict:
    out = {}
    for setup in SETUPS:
        left, right, groups = encode(filter_setup(pairs, setup))
        out[setup] = {
            "n_pairs": int(len(left)),
            "accuracy": cluster_bootstrap(groups, lambda i: accuracy(left[i], right[i]), n_boot, seed),
            "kappa": cluster_bootstrap(groups, lambda i: cohen_kappa(left[i], right[i]), n_boot, seed),
        }
    return out


def _breakdown(pairs: list[LabelPair], key, n_boot: int) -> dict:
    groups: dict = {}
    for p in pairs:
        groups.setdefault(key(p), []).append(p)
    out = {}
    for k in sorted(groups):
        left, right, g = encode(filter_setup(groups[k], "no_ties"))
        out[str(k)] = {
            "n_pairs_with_ties": len(groups[k]),
            "accuracy_with_ties": accuracy(*encode(groups[k])[:2]),
            "n_pairs_no_ties": int(len(left)),
            "accuracy_no_ties": cluster_bootstrap(g, lambda i: accuracy(left[i], right[i]), n_boot),
        }
    return out


def build_report(store: ResultStore, run_id: str, cases: list[PairwiseCase] | None = None,
                 n_boot: int = 2000) -> dict:
    run = store.get_run(run_id)
    if cases is None:
        cases = mtbench.load_cases()
    probe = probe_from_config(run["config"].get("probe"))
    # A probe run is scored against the cases it actually judged (e.g. swapped
    # order with flipped human labels).
    by_id = {c.case_id: probe.apply(c) for c in cases}
    verdicts = store.verdicts(run_id, probe.variant)
    run_cases = [by_id[cid] for cid in run["case_ids"]]

    statuses = Counter(v.status for v in verdicts)
    ok = [v for v in verdicts if v.status == "ok"]
    scored_cases = [by_id[v.case_id] for v in ok]

    pairs = judge_human_pairs(by_id, verdicts)
    hh_pairs = human_human_pairs(scored_cases)

    fresh_latencies = [v.latency_s for v in verdicts if not v.cached and v.latency_s > 0]
    total_cost = sum(v.cost_usd for v in verdicts)

    judge_labels = Counter(v.verdict for v in ok)
    human_labels = Counter(hv.label for c in scored_cases for hv in c.human_votes)
    left, right, _ = encode(pairs)

    return {
        "run_id": run_id,
        "name": run["name"],
        "judge": run["judge_name"],
        "judge_settings": run["judge"],
        "dataset": run["dataset"],
        "dataset_hash": run["dataset_hash"],
        "split": run["split"],
        "fingerprint": run["fingerprint"],
        "probe": probe.describe() if probe.active else None,
        "status": run["status"],
        "created_at": run["created_at"],
        "coverage": {
            "cases_in_run": len(run_cases),
            "verdicts": len(verdicts),
            "scored": len(ok),
            "statuses": dict(statuses),
            "scored_share": len(ok) / len(run_cases) if run_cases else float("nan"),
        },
        "agreement": agreement_stats(pairs, n_boot),
        "human_ceiling": agreement_stats(hh_pairs, n_boot),
        "human_ceiling_cases": sum(1 for c in scored_cases if len(c.human_votes) > 1),
        "by_turn": _breakdown(pairs, lambda p: p.turn, n_boot // 2),
        "by_category": _breakdown(pairs, lambda p: p.category, n_boot // 2),
        "confusion_matrix": {
            "rows_judge_cols_human": LABELS,
            "counts": confusion_matrix(left, right).tolist() if len(left) else [],
        },
        "label_shares": {
            "judge": {k: judge_labels[k] / max(1, len(ok)) for k in LABELS},
            "human": {k: human_labels[k] / max(1, sum(human_labels.values())) for k in LABELS},
        },
        "cost": {
            "total_cost_usd": round(total_cost, 6),
            "marginal_cost_usd": round(sum(v.marginal_cost_usd for v in verdicts), 6),
            "cost_per_1k_judgments_usd": round(1000 * total_cost / len(ok), 4) if ok else None,
            "input_tokens": sum(v.input_tokens for v in verdicts),
            "output_tokens": sum(v.output_tokens for v in verdicts),
            "cached_share": sum(v.cached for v in verdicts) / max(1, len(verdicts)),
        },
        "latency": {
            "fresh_calls": len(fresh_latencies),
            "p50_s": float(np.percentile(fresh_latencies, 50)) if fresh_latencies else None,
            "p95_s": float(np.percentile(fresh_latencies, 95)) if fresh_latencies else None,
            "wall_time_s": run.get("wall_time_s"),
        },
    }


# --- rendering ---------------------------------------------------------------
def _pct(ci: dict) -> str:
    if ci["n"] == 0 or np.isnan(ci["point"]):
        return "n/a"
    return f"{100 * ci['point']:.1f}% [{100 * ci['lo']:.1f}, {100 * ci['hi']:.1f}]"


def _num(ci: dict) -> str:
    if ci["n"] == 0 or np.isnan(ci["point"]):
        return "n/a"
    return f"{ci['point']:.3f} [{ci['lo']:.3f}, {ci['hi']:.3f}]"


def render_markdown(r: dict) -> str:
    a, h, cov, cost, lat = r["agreement"], r["human_ceiling"], r["coverage"], r["cost"], r["latency"]
    s = r["judge_settings"]
    lines = [
        f"# Arbiter report: {r['name']}",
        "",
        f"- Run: `{r['run_id']}` ({r['status']}, {r['created_at']})",
        f"- Judge: `{r['judge']}`" + (f", template `{s['template']}` (hash `{s['template_hash'][:12]}`)" if "template" in s else ""),
        f"- Data: `{r['dataset']}`, split `{r['split']}`, dataset hash `{r['dataset_hash'][:12]}`",
        f"- Fingerprint: `{r['fingerprint'][:16]}`",
        *([f"- Bias probe: `{r['probe']['kind']}` {r['probe']['version']} (cases transformed before judging; "
           "see `arbiter bias` for the bias numbers)"] if r.get("probe") else []),
        "",
        "## Judge-human agreement",
        "",
        "95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.",
        "",
        "| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |",
        "|---|---:|---|---|---|---|",
    ]
    for setup in SETUPS:
        lines.append(
            f"| {setup.replace('_', ' ')} | {a[setup]['n_pairs']} | {_pct(a[setup]['accuracy'])} | "
            f"{_num(a[setup]['kappa'])} | {_pct(h[setup]['accuracy'])} | {_num(h[setup]['kappa'])} |"
        )
    lines += [
        "",
        f"Human ceiling uses the {r['human_ceiling_cases']} scored cases that have two or more expert votes.",
        "",
        "## Coverage",
        "",
        f"- Cases in run: {cov['cases_in_run']}, scored: {cov['scored']} ({100 * cov['scored_share']:.1f}%)",
        f"- Status counts: {json.dumps(cov['statuses'])}",
        "- Parse failures and refusals are excluded from agreement, never counted as a guess.",
        "",
        "## Label shares",
        "",
        "| | A (shown first) | B (shown second) | tie |",
        "|---|---:|---:|---:|",
    ]
    for who in ("judge", "human"):
        sh = r["label_shares"][who]
        lines.append(f"| {who} | {100 * sh['A']:.1f}% | {100 * sh['B']:.1f}% | {100 * sh['tie']:.1f}% |")
    lines += ["", "## Agreement by turn and category (no ties)", "", "| Slice | Pairs | Accuracy |", "|---|---:|---|"]
    for name, block in (("turn", r["by_turn"]), ("category", r["by_category"])):
        for k, v in block.items():
            lines.append(f"| {name} {k} | {v['n_pairs_no_ties']} | {_pct(v['accuracy_no_ties'])} |")
    cm = r["confusion_matrix"]["counts"]
    if cm:
        lines += ["", "## Confusion matrix (rows: judge, columns: human)", "", "| | A | B | tie |", "|---|---:|---:|---:|"]
        for lab, row in zip(LABELS, cm):
            lines.append(f"| {lab} | " + " | ".join(str(x) for x in row) + " |")
    p50 = f"{lat['p50_s']:.2f}s" if lat["p50_s"] is not None else "n/a"
    p95 = f"{lat['p95_s']:.2f}s" if lat["p95_s"] is not None else "n/a"
    per_1k = f"${cost['cost_per_1k_judgments_usd']:.2f}" if cost["cost_per_1k_judgments_usd"] is not None else "n/a"
    lines += [
        "",
        "## Cost and latency",
        "",
        f"- Total cost of the calls behind this run: ${cost['total_cost_usd']:.4f} ({per_1k} per 1,000 judgments)",
        f"- Spent by this run (cache misses only): ${cost['marginal_cost_usd']:.4f}; served from cache: {100 * cost['cached_share']:.1f}%",
        f"- Tokens: {cost['input_tokens']:,} in, {cost['output_tokens']:,} out",
        f"- Latency of fresh calls: p50 {p50}, p95 {p95} ({lat['fresh_calls']} calls)",
        "",
    ]
    return "\n".join(lines)


def save_report(r: dict, out_dir: str | Path = "reports") -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    md, js = out / f"{r['run_id']}.md", out / f"{r['run_id']}.json"
    md.write_text(render_markdown(r))
    js.write_text(json.dumps(r, indent=2, default=float) + "\n")
    return md, js


def leaderboard(store: ResultStore, split: str = "test", cases: list[PairwiseCase] | None = None,
                n_boot: int = 1000, min_sample: int = 20) -> str:
    """Compare judges only on identical case sets.

    Runs are grouped by the exact set of cases they judged. The full split gets the
    main table; each smaller sample (e.g. `--limit 50`) gets its own table, since a
    50-case sample can be much easier or harder than the full split. Within a table,
    each judge appears once (its latest complete run on that case set), and the
    human ceiling is computed on that table's cases. Samples smaller than
    `min_sample` (smoke tests) are left out.
    """
    cases = cases if cases is not None else mtbench.load_cases()
    groups: dict[tuple, dict[str, dict]] = {}
    for run in store.list_runs():  # oldest first, so later runs replace earlier ones
        if run["split"] == split and run["status"] == "complete":
            full = store.get_run(run["run_id"])
            if not datasets.is_pairwise(full["dataset"]):
                continue  # score-mode runs have their own reports (`arbiter scores`)
            if probe_from_config(full["config"].get("probe")).active:
                continue  # probe runs are reported by `arbiter bias`, not ranked here
            case_ids = tuple(sorted(full["case_ids"]))
            if len(case_ids) < min_sample:
                continue
            groups.setdefault(case_ids, {})[run["judge_name"]] = run

    lines = [f"# Leaderboard: MT-Bench human judgments, {split} split", ""]
    if not groups:
        return "\n".join(lines + ["No complete runs yet."]) + "\n"
    header = [
        "| Judge | Cases scored | Accuracy (no ties) | Kappa (no ties) | Accuracy (with ties) | Kappa (with ties) | $ / 1k judgments |",
        "|---|---:|---|---|---|---|---:|",
    ]
    largest = max(len(k) for k in groups)
    for case_ids in sorted(groups, key=lambda k: -len(k)):
        rows = []
        for judge, run in groups[case_ids].items():
            r = build_report(store, run["run_id"], cases, n_boot)
            rows.append((r["agreement"]["no_ties"]["accuracy"]["point"], judge, r))
        rows.sort(key=lambda t: -t[0] if not np.isnan(t[0]) else 1)
        if len(case_ids) == largest:
            lines += [f"## Full comparison: {len(case_ids)} cases", ""]
        else:
            lines += [f"## Sample: {len(case_ids)} cases (same cases for every judge in this table)", "",
                      "Not comparable with the table above: a small sample can be easier or harder than the "
                      "full split. Compare the judges here only with each other.", ""]
        lines += header
        for _, judge, r in rows:
            a, c = r["agreement"], r["cost"]["cost_per_1k_judgments_usd"]
            lines.append(
                f"| `{judge}` | {r['coverage']['scored']} | {_pct(a['no_ties']['accuracy'])} | {_num(a['no_ties']['kappa'])} | "
                f"{_pct(a['with_ties']['accuracy'])} | {_num(a['with_ties']['kappa'])} | {'' if c is None else f'{c:.2f}'} |"
            )
        h = rows[0][2]["human_ceiling"]  # same cases for every row, so any row's ceiling is the table's
        lines += ["", f"Human-human ceiling on these cases: {_pct(h['no_ties']['accuracy'])} (no ties), "
                      f"{_pct(h['with_ties']['accuracy'])} (with ties).", ""]
    return "\n".join(lines).rstrip() + "\n"
