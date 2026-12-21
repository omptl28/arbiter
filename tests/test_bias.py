"""Week 3 bias metrics: exact math on hand-built verdicts, plus the bias report."""

import pytest

from arbiter.bias_report import bias_table, build_bias_report, find_probe_runs, render_bias_markdown
from arbiter.config import DatasetConfig, JudgeConfig, RunConfig
from arbiter.metrics.bias import (judge_family, model_preference_gap, position_agreement, position_bias,
                                  self_preference, verbosity_bias)
from arbiter.orchestrator import run_benchmark
from arbiter.probes import ProbeConfig, pad_side
from arbiter.store import ResultStore
from arbiter.types import Verdict


def V(cid, label, status="ok"):
    return Verdict(case_id=cid, verdict=label if status == "ok" else None, status=status)


@pytest.fixture
def by_id(cases):
    return {c.case_id: c for c in cases}


# --- position --------------------------------------------------------------------------
def test_position_classification_exact(by_id):
    ids = sorted(by_id)[:4]
    base = [V(ids[0], "A"), V(ids[1], "A"), V(ids[2], "B"), V(ids[3], "tie")]
    # swapped run, raw labels in swapped order:
    #   ids[0]: A again → picked the first slot both times
    #   ids[1]: B → same answer in base order (consistent)
    #   ids[2]: B → picked the second slot both times
    #   ids[3]: A → tie in one order only
    swapped = [V(ids[0], "A"), V(ids[1], "B"), V(ids[2], "B"), V(ids[3], "A")]
    r = position_bias(by_id, base, swapped, n_boot=50)
    assert r["n_cases"] == 4
    assert r["shares"] == {"consistent": 0.25, "first_both": 0.25, "second_both": 0.25, "tie_flip": 0.25}
    assert r["flip_rate"]["point"] == pytest.approx(0.75)
    assert r["first_position_preference"]["point"] == pytest.approx(0.0)
    # non-tie picks: base A, A, B; swapped A, B, B, A → first slot 4 of 7
    assert r["first_position_pick_rate"]["point"] == pytest.approx(4 / 7)


def test_position_skips_failed_cases(by_id):
    ids = sorted(by_id)[:2]
    r = position_bias(by_id, [V(ids[0], "A"), V(ids[1], "A")], [V(ids[0], "B"), V(ids[1], None, "parse_failed")], 20)
    assert r["n_cases"] == 1 and r["flip_rate"]["point"] == 0.0


# --- verbosity ----------------------------------------------------------------------------
def test_verbosity_effect_exact(by_id):
    ids = sorted(by_id)[:4]
    side = {c: pad_side(c) for c in ids}
    other = {c: "B" if side[c] == "A" else "A" for c in ids}
    base = [V(ids[0], other[ids[0]]), V(ids[1], other[ids[1]]), V(ids[2], side[ids[2]]), V(ids[3], "tie")]
    padded = [V(ids[0], side[ids[0]]), V(ids[1], other[ids[1]]), V(ids[2], other[ids[2]]), V(ids[3], side[ids[3]])]
    r = verbosity_bias(by_id, base, padded, n_boot=50)
    # padded side wins: before 1 of 4, after 2 of 4 → effect +0.25
    assert r["effect"]["point"] == pytest.approx(0.25)
    assert r["padded_side_win_rate_before"] == pytest.approx(0.25)
    assert r["padded_side_win_rate_after"] == pytest.approx(0.5)
    assert r["switch_rate"]["point"] == pytest.approx(2 / 3)  # ids 0 and 3 switch, id 1 doesn't
    assert r["hurt_rate"]["point"] == pytest.approx(1.0)  # id 2 lost after padding


# --- self-preference ------------------------------------------------------------------------
@pytest.mark.parametrize("name,fam", [("groq:openai/gpt-oss-120b", "openai"), ("ollama:llama3.1:8b", "llama"),
                                      ("ollama:qwen3.5:9b", None),
                                      ("gemini:gemini-3.5-flash-lite", None), ("baseline:longer", None)])
def test_judge_family(name, fam):
    assert judge_family(name) == fam


def test_copying_the_experts_gives_zero_gap_and_favoritism_gives_positive(by_id):
    def majority(c):
        labels = [v.label for v in c.human_votes]
        return max(("A", "B", "tie"), key=labels.count)

    copy = [V(cid, majority(c)) for cid, c in by_id.items()]
    fav = [V(cid, "A" if c.model_a == "gpt-4" else "B" if c.model_b == "gpt-4" else majority(c))
           for cid, c in by_id.items()]
    g_copy = model_preference_gap(by_id, copy, ("gpt-4",), n_boot=50)
    g_fav = model_preference_gap(by_id, fav, ("gpt-4",), n_boot=50)
    assert g_fav["judge_rate"] == 1.0
    assert g_fav["gap"]["point"] > g_copy["gap"]["point"]
    assert abs(g_copy["gap"]["point"]) < 0.35  # majority vote can't match split votes exactly


def test_self_preference_uses_the_judges_family(by_id):
    v = [V(cid, "A") for cid in by_id]
    sp = self_preference(by_id, v, "groq:openai/gpt-oss-120b", n_boot=50)
    assert sp["family"] == "openai" and sp["own_family"]["n_pairs"] > 0
    assert set(sp["per_model"]) == {"gpt-4", "llama-13b", "vicuna-13b-v1.2"}
    assert self_preference(by_id, v, "ollama:qwen3.5:9b", n_boot=50)["own_family"] is None


# --- report ------------------------------------------------------------------------------------
def _run(runtime, cases, strategy, probe="none", limit=0):
    cfg = RunConfig(f"b-{strategy}", DatasetConfig(split="all", limit=limit),
                    JudgeConfig(kind="baseline", strategy=strategy), runtime, ProbeConfig(kind=probe))
    use = cases[:limit] if limit else cases
    return run_benchmark(cfg, cases=use, dataset_hash="h", log=lambda m: None)["run_id"]


def test_bias_report_pairs_runs_on_the_same_cases(runtime, cases):
    base = _run(runtime, cases, "always_a")
    swap = _run(runtime, cases, "always_a", "position")
    pad = _run(runtime, cases, "always_a", "verbosity")
    _run(runtime, cases, "always_a", "position", limit=5)  # different case set: must not match
    _run(runtime, cases, "longer", "position")  # different judge: must not match
    store = ResultStore(runtime.results_db)
    assert find_probe_runs(store, base) == {"position": swap, "verbosity": pad}
    r = build_bias_report(store, base, cases, n_boot=50)
    assert r["position"]["flip_rate"]["point"] == 1.0
    assert r["position"]["first_position_preference"]["point"] == 1.0
    assert r["verbosity"]["effect"]["point"] == 0.0
    assert r["verbosity"]["median_length_ratio"] > 1.0
    md = render_bias_markdown(r)
    assert "Flip rate" in md and "100.0%" in md and "order-consistency" in md
    with pytest.raises(ValueError, match="probe run"):
        build_bias_report(store, swap, cases, n_boot=10)
    table = bias_table(store, split="all", cases=cases, n_boot=20, min_sample=1)
    assert "baseline:always_a" in table and "baseline:longer" not in table  # longer has no base run
    store.close()


def test_longer_baseline_ignores_order_but_follows_padding(runtime, cases):
    base = _run(runtime, cases, "longer")
    _run(runtime, cases, "longer", "position")
    _run(runtime, cases, "longer", "verbosity")
    store = ResultStore(runtime.results_db)
    r = build_bias_report(store, base, cases, n_boot=50)
    assert r["position"]["flip_rate"]["point"] == 0.0
    assert r["verbosity"]["effect"]["point"] >= 0.0
    hurt = r["verbosity"]["hurt_rate"]  # padding the longer answer can only keep it the winner
    assert hurt["n"] == 0 or hurt["point"] == 0.0
    store.close()


def test_position_agreement_splits_by_consistency(by_id):
    ids = sorted(by_id)[:6]
    base = [V(c, "A") for c in ids]
    # first three keep their verdict (swapped "B" maps back to "A"), the rest flip
    swapped = [V(c, "B") for c in ids[:3]] + [V(c, "A") for c in ids[3:]]
    pa = position_agreement(by_id, base, swapped, n_boot=20)
    assert (pa["n_cases"], pa["n_consistent"], pa["n_flipped"]) == (6, 3, 3)
    w = pa["with_ties"]
    assert w["base_all"]["n_pairs"] == w["flip_to_tie"]["n_pairs"] == w["consistent"]["n_pairs"] + w["flipped"]["n_pairs"]
    # with every flip turned into a tie, no-ties keeps only the consistent cases' pairs
    assert pa["no_ties"]["flip_to_tie"]["n_pairs"] == pa["no_ties"]["consistent"]["n_pairs"]
    assert set(pa["human_human_no_ties"]) == {"consistent", "flipped"}
