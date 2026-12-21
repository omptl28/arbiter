"""Metrics for the score modes (Week 4): pointwise and reference-based grading.

Two kinds of ground truth:

1. Human scores per answer (HelpSteer2, 0-4 per criterion). Per criterion:
   - Spearman rho and Kendall tau-b: does the judge rank answers like people do?
     These work for any scale, including the length baseline's raw character counts.
   - Pearson r.
   - On the same 0-4 scale only: quadratic weighted kappa, exact agreement and
     agreement within one point.
   - Within-prompt pairs: each HelpSteer2 prompt has two responses. Where people
     rated them differently, does the judge's score order them the same way?
     This is the pointwise judge doing a pairwise job.

2. Pairwise expert votes (MT-Bench). Each answer is scored on its own, then the
   two scores of every pair become a verdict (higher score wins, equal = tie).
   That verdict goes through exactly the same agreement metrics as the pairwise
   judge, so the modes are compared on the same cases and the same votes.
   Also: Spearman between each answer's score and its human win rate.

All CIs are cluster bootstraps over the case's group (MT-Bench question,
HelpSteer2 prompt).
"""

from __future__ import annotations

from collections import defaultdict

import numpy as np
from scipy.stats import kendalltau, rankdata

from arbiter.metrics.bootstrap import cluster_bootstrap
from arbiter.types import PairwiseCase, ScoreCase, Verdict


def judge_value(scores: dict[str, float], criterion: str) -> float:
    """The judge's number for `criterion`: the criterion itself, else "overall",
    else the judge's only score (baselines give one number for everything)."""
    if criterion in scores:
        return scores[criterion]
    if "overall" in scores:
        return scores["overall"]
    if len(scores) == 1:
        return next(iter(scores.values()))
    raise KeyError(f"judge gave no score for {criterion!r}")


def _ok(verdicts: list[Verdict]) -> dict[str, Verdict]:
    return {v.case_id: v for v in verdicts if v.status == "ok" and v.scores}


def _pearson(x: np.ndarray, y: np.ndarray) -> float:
    if len(x) < 3 or x.std() == 0 or y.std() == 0:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


def spearman(x, y) -> float:
    x, y = np.asarray(x, float), np.asarray(y, float)
    return _pearson(rankdata(x), rankdata(y)) if len(x) >= 3 else float("nan")


def kendall(x, y) -> float:
    if len(x) < 3:
        return float("nan")
    t = kendalltau(x, y).statistic  # tau-b: handles the many ties on a 0-4 scale
    return float(t) if t == t else float("nan")


def quadratic_weighted_kappa(a, b, lo: int, hi: int) -> float:
    a = np.asarray(a, int) - lo
    b = np.asarray(b, int) - lo
    k = hi - lo + 1
    if len(a) == 0:
        return float("nan")
    obs = np.zeros((k, k))
    np.add.at(obs, (a, b), 1)
    w = np.array([[(i - j) ** 2 for j in range(k)] for i in range(k)], float) / (k - 1) ** 2
    exp = np.outer(obs.sum(1), obs.sum(0)) / len(a)
    denom = (w * exp).sum()
    return float(1 - (w * obs).sum() / denom) if denom > 0 else float("nan")


# --- 1. human scores per answer ----------------------------------------------------
def score_agreement(cases: dict[str, ScoreCase], verdicts: list[Verdict], criterion: str,
                    same_scale: tuple[int, int] | None = None, n_boot: int = 2000) -> dict:
    ok = _ok(verdicts)
    ids = sorted(cid for cid in ok if criterion in cases[cid].human)
    j = np.array([judge_value(ok[c].scores, criterion) for c in ids], float)
    h = np.array([cases[c].human[criterion] for c in ids], float)
    g = np.array([cases[c].group_id for c in ids])
    out = {
        "n": len(ids),
        "spearman": cluster_bootstrap(g, lambda i: spearman(j[i], h[i]), n_boot),
        "kendall": cluster_bootstrap(g, lambda i: kendall(j[i], h[i]), max(200, n_boot // 4)),
        "pearson": cluster_bootstrap(g, lambda i: _pearson(j[i], h[i]), n_boot),
        "judge_mean": float(j.mean()) if len(j) else float("nan"),
        "human_mean": float(h.mean()) if len(h) else float("nan"),
    }
    if same_scale is not None:
        lo, hi = same_scale
        out["qwk"] = cluster_bootstrap(g, lambda i: quadratic_weighted_kappa(j[i], h[i], lo, hi), n_boot)
        out["exact"] = cluster_bootstrap(g, lambda i: float(np.mean(j[i] == h[i])) if len(i) else float("nan"), n_boot)
        out["within_1"] = cluster_bootstrap(
            g, lambda i: float(np.mean(np.abs(j[i] - h[i]) <= 1)) if len(i) else float("nan"), n_boot)
        out["confusion"] = [[int(np.sum((j == a) & (h == b))) for b in range(lo, hi + 1)] for a in range(lo, hi + 1)]
    return out


def within_prompt_pairs(cases: dict[str, ScoreCase], verdicts: list[Verdict], criterion: str,
                        n_boot: int = 2000) -> dict:
    """Prompts with two scored responses that people rated differently: does the judge order them the same way?"""
    ok = _ok(verdicts)
    by_group: dict[int, list[str]] = defaultdict(list)
    for cid in ok:
        if criterion in cases[cid].human:
            by_group[cases[cid].group_id].append(cid)
    groups, right, judge_tie = [], [], []
    for gid, ids in by_group.items():
        if len(ids) != 2:
            continue
        a, b = sorted(ids)
        dh = cases[a].human[criterion] - cases[b].human[criterion]
        if dh == 0:
            continue
        dj = judge_value(ok[a].scores, criterion) - judge_value(ok[b].scores, criterion)
        groups.append(gid)
        judge_tie.append(dj == 0)
        right.append(np.sign(dj) == np.sign(dh))
    groups_a, right_a, tie_a = np.array(groups), np.array(right, float), np.array(judge_tie, float)
    keep = tie_a == 0
    return {
        "n_pairs": len(groups),
        "judge_tie_share": float(tie_a.mean()) if len(tie_a) else float("nan"),
        # Among pairs where the judge picked a side: share it got right
        "accuracy_no_ties": cluster_bootstrap(groups_a[keep], lambda i: float(right_a[keep][i].mean())
                                              if len(i) else float("nan"), n_boot),
        # Every pair, a judge tie counting as half right
        "accuracy_ties_half": cluster_bootstrap(groups_a, lambda i: float((right_a[i] + 0.5 * tie_a[i]).mean())
                                                if len(i) else float("nan"), n_boot),
    }


# --- 2. pairwise expert votes (MT-Bench) ----------------------------------------------
def answer_key(question_id: int, turn: int, model: str) -> str:
    from arbiter.data.scoresets import single_case_id

    return single_case_id(question_id, turn, model)


def derived_verdicts(pair_cases: list[PairwiseCase], verdicts: list[Verdict], criterion: str = "overall"
                     ) -> list[Verdict]:
    """One pairwise verdict per case whose two answers were both scored: higher score wins, equal is a tie."""
    ok = _ok(verdicts)
    out = []
    for c in pair_cases:
        ka, kb = answer_key(c.question_id, c.turn, c.model_a), answer_key(c.question_id, c.turn, c.model_b)
        if ka not in ok or kb not in ok:
            continue
        sa, sb = judge_value(ok[ka].scores, criterion), judge_value(ok[kb].scores, criterion)
        out.append(Verdict(case_id=c.case_id, status="ok", verdict="A" if sa > sb else "B" if sb > sa else "tie",
                           rationale=f"scores {sa:g} vs {sb:g}"))
    return out


def human_win_rates(pair_cases: list[PairwiseCase]) -> dict[str, tuple[float, int, int]]:
    """answer key -> (share of expert votes it won, a tie counting half; votes; question id)."""
    won: dict[str, float] = defaultdict(float)
    n: dict[str, int] = defaultdict(int)
    qid: dict[str, int] = {}
    for c in pair_cases:
        ka, kb = answer_key(c.question_id, c.turn, c.model_a), answer_key(c.question_id, c.turn, c.model_b)
        for v in c.human_votes:
            won[ka] += 1.0 if v.label == "A" else 0.5 if v.label == "tie" else 0.0
            won[kb] += 1.0 if v.label == "B" else 0.5 if v.label == "tie" else 0.0
            n[ka] += 1
            n[kb] += 1
        qid[ka] = qid[kb] = c.question_id
    return {k: (won[k] / n[k], n[k], qid[k]) for k in n}


def win_rate_correlation(pair_cases: list[PairwiseCase], verdicts: list[Verdict], criterion: str = "overall",
                         n_boot: int = 2000) -> dict:
    ok = _ok(verdicts)
    rates = human_win_rates(pair_cases)
    ids = sorted(k for k in rates if k in ok)
    j = np.array([judge_value(ok[k].scores, criterion) for k in ids], float)
    h = np.array([rates[k][0] for k in ids], float)
    g = np.array([rates[k][2] for k in ids])
    return {"n_answers": len(ids), "spearman": cluster_bootstrap(g, lambda i: spearman(j[i], h[i]), n_boot)}


def score_distribution(verdicts: list[Verdict]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for v in _ok(verdicts).values():
        for k, x in v.scores.items():
            out[k][f"{x:g}"] += 1
    return {k: dict(sorted(d.items(), key=lambda t: float(t[0]))) for k, d in out.items()}
