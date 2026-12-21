"""Checks against the real MT-Bench file. Skipped until `arbiter data fetch` has run."""

from collections import Counter

import pytest

from arbiter.data import mtbench
from arbiter.metrics.agreement import human_human_pairs
from arbiter.report import agreement_stats

pytestmark = pytest.mark.skipif(not mtbench.PROCESSED_PATH.exists(), reason="run `arbiter data fetch` first")


@pytest.fixture(scope="module")
def real_cases():
    return mtbench.load_cases()


def test_shape(real_cases):
    assert len(real_cases) == 1814
    assert sum(len(c.human_votes) for c in real_cases) == 3355
    assert Counter(c.split for c in real_cases) == {"test": 1251, "dev": 563}


def test_presentation_order_is_balanced(real_cases):
    labels = Counter(v.label for c in real_cases for v in c.human_votes)
    assert abs(labels["A"] - labels["B"]) / (labels["A"] + labels["B"]) < 0.05


def test_human_human_agreement_matches_published_range(real_cases):
    # Zheng et al. (2023) report about 63% (with ties) and 81% (without ties).
    st = agreement_stats(human_human_pairs(real_cases), n_boot=200)
    assert 0.60 < st["with_ties"]["accuracy"]["point"] < 0.70
    assert 0.78 < st["no_ties"]["accuracy"]["point"] < 0.86
