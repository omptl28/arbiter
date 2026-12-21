"""Judge-human agreement.

Unit of comparison: one (judge verdict, human vote) pair. A case with three
expert votes contributes three pairs. This matches Zheng et al. (2023) and
uses every human label instead of collapsing them to a majority (which would
throw away the disagreement between experts and needs an arbitrary tie-break).

Two setups, also as in Zheng et al.:
  with_ties  3 classes (A, B, tie); every pair counts.
  no_ties    drop any pair where the judge or the human said "tie"; what is
             left is "did they pick the same winner?"

Metrics:
  accuracy   share of pairs where the two labels match.
  kappa      Cohen's kappa: agreement corrected for chance.
             kappa = (p_observed - p_chance) / (1 - p_chance), where p_chance
             comes from each rater's own label frequencies. 0 means no better
             than chance, 1 is perfect. A judge that always says "A" can reach
             50% accuracy on a balanced no-tie set but gets kappa 0.

Human-human agreement on the same cases is the ceiling: a judge cannot be
expected to agree with one expert more than experts agree with each other.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import numpy as np

from arbiter.types import PairwiseCase, Verdict

LABELS = ("A", "B", "tie")
_IDX = {label: i for i, label in enumerate(LABELS)}


@dataclass(frozen=True)
class LabelPair:
    left: str  # judge label (or human 1 for human-human)
    right: str  # human label (or human 2)
    group: int  # question id, the unit the bootstrap resamples
    case_id: str
    turn: int
    category: str


def judge_human_pairs(cases: dict[str, PairwiseCase], verdicts: list[Verdict]) -> list[LabelPair]:
    """One pair per (scored verdict, human vote). Verdicts that failed are skipped
    here; they are reported separately as coverage, never counted as a guess."""
    out = []
    for v in verdicts:
        if v.status != "ok" or v.verdict is None:
            continue
        c = cases[v.case_id]
        for hv in c.human_votes:
            out.append(LabelPair(v.verdict, hv.label, c.question_id, c.case_id, c.turn, c.category))
    return out


def human_human_pairs(cases: list[PairwiseCase]) -> list[LabelPair]:
    """Every pair of distinct annotators who voted on the same case."""
    out = []
    for c in cases:
        for h1, h2 in combinations(c.human_votes, 2):
            if h1.annotator != h2.annotator:
                out.append(LabelPair(h1.label, h2.label, c.question_id, c.case_id, c.turn, c.category))
    return out


def filter_setup(pairs: list[LabelPair], setup: str) -> list[LabelPair]:
    if setup == "with_ties":
        return pairs
    if setup == "no_ties":
        return [p for p in pairs if p.left != "tie" and p.right != "tie"]
    raise ValueError("setup must be 'with_ties' or 'no_ties'")


def encode(pairs: list[LabelPair]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    left = np.array([_IDX[p.left] for p in pairs], dtype=np.int64)
    right = np.array([_IDX[p.right] for p in pairs], dtype=np.int64)
    groups = np.array([p.group for p in pairs], dtype=np.int64)
    return left, right, groups


def accuracy(left: np.ndarray, right: np.ndarray) -> float:
    if len(left) == 0:
        return float("nan")
    return float(np.mean(left == right))


def confusion_matrix(left: np.ndarray, right: np.ndarray, k: int = len(LABELS)) -> np.ndarray:
    """Rows: left rater (judge). Columns: right rater (human)."""
    return np.bincount(left * k + right, minlength=k * k).reshape(k, k)


def cohen_kappa(left: np.ndarray, right: np.ndarray, k: int = len(LABELS)) -> float:
    n = len(left)
    if n == 0:
        return float("nan")
    cm = confusion_matrix(left, right, k).astype(float)
    p_obs = np.trace(cm) / n
    p_chance = float(np.dot(cm.sum(axis=1), cm.sum(axis=0))) / (n * n)
    if p_chance >= 1.0:  # both raters used one identical label everywhere: undefined
        return float("nan")
    return float((p_obs - p_chance) / (1.0 - p_chance))
