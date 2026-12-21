import numpy as np
import pytest
from sklearn.metrics import cohen_kappa_score

from arbiter.metrics.agreement import (
    accuracy,
    cohen_kappa,
    confusion_matrix,
    encode,
    filter_setup,
    human_human_pairs,
    judge_human_pairs,
)
from arbiter.metrics.bootstrap import cluster_bootstrap
from arbiter.types import Verdict


@pytest.mark.parametrize("seed", range(5))
def test_kappa_matches_sklearn(seed):
    rng = np.random.default_rng(seed)
    y1 = rng.integers(0, 3, 300)
    y2 = np.where(rng.random(300) < 0.6, y1, rng.integers(0, 3, 300))
    assert cohen_kappa(y1, y2) == pytest.approx(cohen_kappa_score(y1, y2), abs=1e-12)


def test_kappa_edge_cases():
    same = np.array([0, 1, 2, 0, 1])
    assert cohen_kappa(same, same) == pytest.approx(1.0)
    const = np.zeros(10, dtype=int)
    assert np.isnan(cohen_kappa(const, const))  # undefined: chance agreement is 1
    # A constant judge against varied humans is exactly chance level.
    assert cohen_kappa(const, np.array([0, 1] * 5)) == pytest.approx(0.0)
    assert np.isnan(cohen_kappa(np.array([], dtype=int), np.array([], dtype=int)))


def test_accuracy_and_confusion():
    j = np.array([0, 0, 1, 2])
    h = np.array([0, 1, 1, 1])
    assert accuracy(j, h) == 0.5
    cm = confusion_matrix(j, h)
    assert cm.tolist() == [[1, 1, 0], [0, 1, 0], [0, 1, 0]]
    assert cm.sum() == 4


def test_judge_human_pairs_skip_failed_verdicts(cases):
    by_id = {c.case_id: c for c in cases}
    vs = [Verdict(case_id=cases[0].case_id, status="ok", verdict="A"),
          Verdict(case_id=cases[1].case_id, status="parse_failed")]
    pairs = judge_human_pairs(by_id, vs)
    assert len(pairs) == len(cases[0].human_votes)
    assert all(p.left == "A" and p.group == cases[0].question_id for p in pairs)


def test_human_human_pairs_counts(cases):
    c3 = [c for c in cases if len(c.human_votes) == 3]
    assert len(human_human_pairs(c3)) == 3 * len(c3)  # C(3, 2) = 3 per case
    c1 = [c for c in cases if len(c.human_votes) == 1]
    assert human_human_pairs(c1) == []


def test_no_ties_setup_drops_tie_pairs(cases):
    pairs = human_human_pairs(cases)
    kept = filter_setup(pairs, "no_ties")
    assert all("tie" not in (p.left, p.right) for p in kept)
    assert len(kept) < len(pairs)


def test_bootstrap_is_reproducible_and_brackets_point():
    rng = np.random.default_rng(0)
    groups = np.repeat(np.arange(40), 10)
    hits = (rng.random(400) < 0.7).astype(float)
    stat = lambda i: float(hits[i].mean())
    a = cluster_bootstrap(groups, stat, n_boot=500, seed=1)
    b = cluster_bootstrap(groups, stat, n_boot=500, seed=1)
    assert a == b
    assert a["lo"] <= a["point"] <= a["hi"]
    assert a["n"] == 400 and a["n_groups"] == 40


def test_grouped_bootstrap_is_wider_for_clustered_data():
    # Each group is all-right or all-wrong: only 40 independent observations, not 400.
    rng = np.random.default_rng(0)
    group_outcome = rng.random(40) < 0.6
    groups = np.repeat(np.arange(40), 10)
    hits = np.repeat(group_outcome, 10).astype(float)
    stat = lambda i: float(hits[i].mean())
    grouped = cluster_bootstrap(groups, stat, n_boot=800, seed=0)
    naive = cluster_bootstrap(np.arange(400), stat, n_boot=800, seed=0)
    assert (grouped["hi"] - grouped["lo"]) > 2 * (naive["hi"] - naive["lo"])


def test_bootstrap_empty():
    r = cluster_bootstrap(np.array([], dtype=int), lambda i: float("nan"))
    assert r["n"] == 0 and np.isnan(r["lo"])


def test_encode_round_trip(cases):
    left, right, groups = encode(human_human_pairs(cases))
    assert len(left) == len(right) == len(groups)
    assert set(np.unique(left)) <= {0, 1, 2}
