"""Week 4 calibration: ECE and friends on hand-built numbers, and the reliability diagram."""

import xml.dom.minidom

import numpy as np
import pytest

from arbiter.metrics.calibration import (auroc, brier, calibration_stats, confidence_pairs, ece, mce,
                                         reliability_bins)
from arbiter.plots import reliability_svg
from arbiter.types import Verdict


def test_ece_by_hand():
    conf = np.array([0.95, 0.95, 0.95, 0.95, 0.65, 0.65])
    correct = np.array([1, 1, 1, 0, 1, 0], float)
    # bin 0.9-1.0: |0.75 - 0.95| = 0.2, weight 4/6; bin 0.6-0.7: |0.5 - 0.65| = 0.15, weight 2/6
    assert ece(conf, correct) == pytest.approx(4 / 6 * 0.2 + 2 / 6 * 0.15)
    assert mce(conf, correct, min_n=1) == pytest.approx(0.2)
    assert brier(conf, correct) == pytest.approx(np.mean((conf - correct) ** 2))


def test_perfect_calibration_and_top_bin_edge():
    conf = np.array([1.0, 1.0, 0.5, 0.5])
    correct = np.array([1, 1, 1, 0], float)
    assert ece(conf, correct) == pytest.approx(0.0)
    bins = reliability_bins(conf, correct)
    assert bins[-1]["n"] == 2 and bins[5]["n"] == 2  # confidence 1.0 lands in the top bin


def test_auroc():
    assert auroc(np.array([0.9, 0.8, 0.2, 0.1]), np.array([1, 1, 0, 0], float)) == 1.0
    assert auroc(np.array([0.5, 0.5, 0.5, 0.5]), np.array([1, 0, 1, 0], float)) == 0.5
    assert np.isnan(auroc(np.array([0.5]), np.array([1.0])))


def test_confidence_pairs_follow_the_agreement_setups(cases):
    by_id = {c.case_id: c for c in cases}
    v = [Verdict(case_id=c.case_id, verdict="A", confidence=0.9) for c in cases]
    v.append(Verdict(case_id=cases[0].case_id, verdict=None, status="parse_failed"))
    conf, correct, groups, _ = confidence_pairs(by_id, v, "with_ties")
    assert len(conf) == sum(len(c.human_votes) for c in cases)
    conf_nt, correct_nt, _, _ = confidence_pairs(by_id, v, "no_ties")
    assert len(conf_nt) == sum(hv.label != "tie" for c in cases for hv in c.human_votes)
    st = calibration_stats(by_id, v, n_boot=50, consistent_ids={cases[0].case_id})
    w = st["with_ties"]
    assert w["mean_confidence"] == pytest.approx(0.9)
    assert w["gap"]["point"] == pytest.approx(0.9 - w["accuracy"])
    assert 0 < w["order_consistency"]["share_consistent"] < 1


def test_reliability_svg_renders_and_limits_series():
    bins = reliability_bins(np.array([0.95, 0.85, 0.65] * 10), np.array([1, 0, 1] * 10, float))
    svg = reliability_svg([("Judge A", bins, "ECE 0.1 | conf 80%"), ("Judge B", bins, "ECE 0.2")], "Title & <test>")
    doc = xml.dom.minidom.parseString(svg)  # well-formed, and the title is escaped
    assert doc.documentElement.tagName == "svg" and "Judge B" in svg and "&amp;" in svg
    assert svg.count("<title>") >= 6  # hover tooltips on points and bars
    assert "prefers-color-scheme: dark" in svg
    with pytest.raises(ValueError):
        reliability_svg([("x", bins, "")] * 4, "too many")
