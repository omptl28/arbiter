"""Cluster (grouped) bootstrap confidence intervals.

Why grouped: the pairs are not independent. All cases built from one MT-Bench
question share the same prompt, and its difficulty affects every pair from it.
Resampling single pairs would pretend we have ~2,000 independent observations
and give intervals that are too narrow. Instead we resample whole questions
(with replacement) and recompute the metric on all pairs of the drawn
questions. It is the same reason grouped cross-validation exists.

Interval: percentile method, 95% by default, 2,000 resamples, fixed seed, so
the interval itself is reproducible.
"""

from __future__ import annotations

from typing import Callable

import numpy as np


def cluster_bootstrap(
    groups: np.ndarray,
    stat: Callable[[np.ndarray], float],
    n_boot: int = 2000,
    seed: int = 0,
    alpha: float = 0.05,
) -> dict:
    """`stat(idx)` computes the metric on the rows `idx`. Returns point, lo, hi."""
    n = len(groups)
    point = stat(np.arange(n))
    if n == 0:
        return {"point": point, "lo": float("nan"), "hi": float("nan"), "n": 0, "n_groups": 0}

    uniq, inverse = np.unique(groups, return_inverse=True)
    order = np.argsort(inverse, kind="stable")
    counts = np.bincount(inverse)
    starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
    members = [order[s : s + c] for s, c in zip(starts, counts)]

    rng = np.random.default_rng(seed)
    stats = np.empty(n_boot)
    for b in range(n_boot):
        drawn = rng.integers(0, len(uniq), size=len(uniq))
        idx = np.concatenate([members[g] for g in drawn])
        stats[b] = stat(idx)

    lo, hi = np.nanpercentile(stats, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return {"point": float(point), "lo": float(lo), "hi": float(hi), "n": int(n), "n_groups": int(len(uniq))}
