"""Calibration (Week 4): when the judge says it is 90% sure, is it right 90% of the time?

The pairwise template asks for "confidence": the judge's probability that its
verdict matches what a careful expert would choose. Calibration is checked at
the same unit as agreement: one (judge verdict, expert vote) pair, with the
verdict's confidence and whether it matched that vote.

  with_ties   every pair counts (a judge "A" against an expert "tie" is wrong).
              This is what the confidence was defined against.
  no_ties     pairs where neither said tie, as in the agreement tables.

Measures (cluster-bootstrap CIs by question):
  ECE     expected calibration error: bin pairs by confidence (10 equal-width
          bins), take |accuracy - mean confidence| per bin, weight by bin size.
          0 = perfectly calibrated.
  MCE     the largest per-bin gap (bins with at least 20 pairs).
  Brier   mean squared error of confidence as a probability of being right.
  gap     mean confidence - accuracy (> 0 means overconfident).
  AUROC   does higher confidence go with being right? 0.5 = no signal. A judge
          can be badly calibrated yet still rank its verdicts well, and the
          other way round; that's why both are reported.

Order-consistency (from a Week 3 position-probe run) is a second confidence
signal: a verdict that survives swapping the answers. Its AUROC is reported
next to the stated confidence's.
"""

from __future__ import annotations

import numpy as np

from arbiter.metrics.bootstrap import cluster_bootstrap
from arbiter.types import PairwiseCase, Verdict

N_BINS = 10
MIN_BIN_FOR_MCE = 20


def confidence_pairs(cases: dict[str, PairwiseCase], verdicts: list[Verdict], setup: str = "with_ties"):
    """Arrays (confidence, correct, group, case_id) at the vote level."""
    conf, correct, groups, ids = [], [], [], []
    for v in verdicts:
        if v.status != "ok" or v.verdict is None or v.confidence is None:
            continue
        if setup == "no_ties" and v.verdict == "tie":
            continue
        c = cases[v.case_id]
        for hv in c.human_votes:
            if setup == "no_ties" and hv.label == "tie":
                continue
            conf.append(v.confidence)
            correct.append(v.verdict == hv.label)
            groups.append(c.question_id)
            ids.append(v.case_id)
    return (np.array(conf, float), np.array(correct, float), np.array(groups), np.array(ids))


def _bin_index(conf: np.ndarray, n_bins: int = N_BINS) -> np.ndarray:
    return np.minimum((conf * n_bins).astype(int), n_bins - 1)  # confidence 1.0 goes in the top bin


def ece(conf: np.ndarray, correct: np.ndarray, n_bins: int = N_BINS) -> float:
    if len(conf) == 0:
        return float("nan")
    b = _bin_index(conf, n_bins)
    total = 0.0
    for k in range(n_bins):
        m = b == k
        if m.any():
            total += m.mean() * abs(correct[m].mean() - conf[m].mean())
    return float(total)


def mce(conf: np.ndarray, correct: np.ndarray, n_bins: int = N_BINS, min_n: int = MIN_BIN_FOR_MCE) -> float:
    b = _bin_index(conf, n_bins)
    gaps = [abs(correct[b == k].mean() - conf[b == k].mean()) for k in range(n_bins) if (b == k).sum() >= min_n]
    return float(max(gaps)) if gaps else float("nan")


def brier(conf: np.ndarray, correct: np.ndarray) -> float:
    return float(np.mean((conf - correct) ** 2)) if len(conf) else float("nan")


def auroc(score: np.ndarray, correct: np.ndarray) -> float:
    """Probability that a random right pair scores higher than a random wrong one (ties count half)."""
    pos, neg = score[correct == 1], score[correct == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    from scipy.stats import rankdata

    r = rankdata(np.concatenate([pos, neg]))
    return float((r[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def reliability_bins(conf: np.ndarray, correct: np.ndarray, n_bins: int = N_BINS) -> list[dict]:
    b = _bin_index(conf, n_bins)
    out = []
    for k in range(n_bins):
        m = b == k
        out.append({"lo": k / n_bins, "hi": (k + 1) / n_bins, "n": int(m.sum()),
                    "mean_confidence": float(conf[m].mean()) if m.any() else None,
                    "accuracy": float(correct[m].mean()) if m.any() else None})
    return out


def calibration_stats(cases: dict[str, PairwiseCase], verdicts: list[Verdict], n_boot: int = 2000,
                      consistent_ids: set[str] | None = None) -> dict:
    out = {}
    for setup in ("with_ties", "no_ties"):
        conf, correct, g, ids = confidence_pairs(cases, verdicts, setup)
        d = {
            "n_pairs": int(len(conf)),
            "accuracy": float(correct.mean()) if len(conf) else float("nan"),
            "mean_confidence": float(conf.mean()) if len(conf) else float("nan"),
            "ece": cluster_bootstrap(g, lambda i: ece(conf[i], correct[i]), n_boot),
            "mce": mce(conf, correct),
            "brier": cluster_bootstrap(g, lambda i: brier(conf[i], correct[i]), n_boot),
            "gap": cluster_bootstrap(g, lambda i: float(conf[i].mean() - correct[i].mean()) if len(i) else float("nan"),
                                     n_boot),
            "auroc": cluster_bootstrap(g, lambda i: auroc(conf[i], correct[i]), max(200, n_boot // 2)),
            "bins": reliability_bins(conf, correct),
            "share_at_or_above_0_95": float(np.mean(conf >= 0.95)) if len(conf) else float("nan"),
        }
        if consistent_ids is not None and len(conf):
            cons = np.array([cid in consistent_ids for cid in ids], float)
            d["order_consistency"] = {
                "auroc": cluster_bootstrap(g, lambda i: auroc(cons[i], correct[i]), max(200, n_boot // 2)),
                "share_consistent": float(cons.mean()),
                "accuracy_consistent": float(correct[cons == 1].mean()) if (cons == 1).any() else float("nan"),
                "accuracy_flipped": float(correct[cons == 0].mean()) if (cons == 0).any() else float("nan"),
                # Combined signal: stated confidence, but halved when the verdict flips with order
                "auroc_combined": cluster_bootstrap(g, lambda i: auroc((conf * (0.5 + 0.5 * cons))[i], correct[i]),
                                                    max(200, n_boot // 2)),
            }
        out[setup] = d
    return out
