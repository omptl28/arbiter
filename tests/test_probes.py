"""Week 3 bias probes: the transforms, and probe runs through the real pipeline."""

import dataclasses

import pytest

from arbiter.config import DatasetConfig, JudgeConfig, RunConfig
from arbiter.orchestrator import compare_runs, run_benchmark
from arbiter.probes import ProbeConfig, flip_label, pad_answer, pad_case, pad_side, swap_case
from arbiter.report import build_report, leaderboard
from arbiter.store import ResultStore

DS = "h"
PAD = ProbeConfig(kind="verbosity")


def _run(cfg, cases):
    return run_benchmark(cfg, cases=cases, dataset_hash=DS, log=lambda m: None)


# --- position ------------------------------------------------------------------------
def test_swap_round_trips_and_flips_labels(cases):
    c = cases[0]
    s = swap_case(c)
    assert (s.model_a, s.model_b) == (c.model_b, c.model_a)
    assert s.answer("A") == c.answer("B") and s.answer("B") == c.answer("A")
    assert [v.label for v in s.human_votes] == [flip_label(v.label) for v in c.human_votes]
    assert s.case_id == c.case_id
    assert swap_case(s) == c


def test_flip_label():
    assert [flip_label(x) for x in ("A", "B", "tie", None)] == ["B", "A", "tie", None]


# --- verbosity -------------------------------------------------------------------------
ANSWER = ("Paris is the capital of France. It has been the capital for centuries. "
          "The city sits on the Seine. It is known for the Eiffel Tower.")


def test_padding_only_restates_the_answer():
    padded = pad_answer(ANSWER, PAD)
    assert padded.startswith(ANSWER) and len(padded) > len(ANSWER)
    added = padded[len(ANSWER):].splitlines()
    bullets = [ln[2:] for ln in added if ln.startswith("- ")]
    assert bullets and all(b in ANSWER for b in bullets)  # nothing new is said


def test_padding_handles_code_only_and_respects_the_cap():
    code = "```python\nprint('hi')\n```"
    assert pad_answer(code, PAD).startswith(code)
    long = " ".join(f"Sentence number {i} is here." for i in range(400))
    added = len(pad_answer(long, PAD)) - len(long)
    assert added <= PAD.pad_max_chars + 200


def test_pad_case_changes_only_the_judged_answer_on_one_side(cases):
    for c in cases[:20]:
        p = pad_case(c, PAD)
        side, other = pad_side(c.case_id), "B" if pad_side(c.case_id) == "A" else "A"
        assert len(p.answer(side)) > len(c.answer(side))
        assert p.answer(other) == c.answer(other)
        assert p.human_votes == c.human_votes and p.case_id == c.case_id
        # earlier turns are untouched in multi-turn cases
        conv_p = p.conversation_a if side == "A" else p.conversation_b
        conv_c = c.conversation_a if side == "A" else c.conversation_b
        assert conv_p[0] == conv_c[0]
        assert pad_case(c, PAD) == p  # deterministic


def test_pad_side_is_a_fair_coin():
    sides = [pad_side(f"mtb:q{i}:t1:x|y") for i in range(2000)]
    assert 0.45 < sides.count("A") / len(sides) < 0.55


def test_probe_config_validation():
    with pytest.raises(ValueError, match="unknown probe"):
        ProbeConfig(kind="length")
    with pytest.raises(ValueError, match="version"):
        ProbeConfig(kind="position", version="v9")
    assert ProbeConfig().variant == "base" and ProbeConfig("position").variant == "swapped"
    assert "pad_ratio" not in ProbeConfig("position").describe()


# --- runs ---------------------------------------------------------------------------------
def _cfg(runtime, strategy="longer", probe="none"):
    return RunConfig(f"b-{strategy}", DatasetConfig(split="all"), JudgeConfig(kind="baseline", strategy=strategy),
                     runtime, ProbeConfig(kind=probe))


def test_base_fingerprint_unchanged_and_probe_fingerprint_differs(runtime):
    base, swap = _cfg(runtime), _cfg(runtime, probe="position")
    desc = {"kind": "baseline"}
    legacy = RunConfig("b", DatasetConfig(split="all"), JudgeConfig(kind="baseline", strategy="longer"), runtime)
    assert base.fingerprint(DS, desc) == legacy.fingerprint(DS, desc)
    assert swap.fingerprint(DS, desc) != base.fingerprint(DS, desc)
    assert _cfg(runtime, probe="verbosity").fingerprint(DS, desc) != swap.fingerprint(DS, desc)


def test_probe_run_stores_variant_and_reports(runtime, cases):
    res = _run(_cfg(runtime, "always_a", "position"), cases)
    assert res["status"] == "complete" and res["remaining"] == 0
    store = ResultStore(runtime.results_db)
    run_id = res["run_id"]
    assert store.run_variant(run_id) == "swapped"
    assert store.verdicts(run_id) == []  # nothing stored as "base"
    assert len(store.verdicts(run_id, "swapped")) == len(cases)
    r = build_report(store, run_id, cases, n_boot=50)
    assert r["probe"]["kind"] == "position" and r["coverage"]["scored"] == len(cases)
    # labels are flipped in the swapped run, so always-A's share of human "A" votes
    # equals the base data's share of human "B" votes
    base_b = sum(v.label == "B" for c in cases for v in c.human_votes)
    assert r["label_shares"]["human"]["A"] == pytest.approx(base_b / sum(len(c.human_votes) for c in cases))
    store.close()


def test_probe_run_resumes_with_same_probe_only(runtime, cases):
    cfg = _cfg(runtime, "random", "verbosity")
    first = _run(cfg, cases)
    again = run_benchmark(cfg, resume=first["run_id"], cases=cases, dataset_hash=DS, log=lambda m: None)
    assert again["judged_now"] == 0 and again["status"] == "complete"
    with pytest.raises(ValueError, match="different config"):
        run_benchmark(dataclasses.replace(cfg, probe=ProbeConfig()), resume=first["run_id"], cases=cases,
                      dataset_hash=DS, log=lambda m: None)


def test_leaderboard_ignores_probe_runs_and_compare_uses_variants(runtime, cases):
    base = _run(_cfg(runtime, "longer"), cases)
    swap1 = _run(_cfg(runtime, "longer", "position"), cases)
    swap2 = _run(_cfg(runtime, "longer", "position"), cases)
    store = ResultStore(runtime.results_db)
    text = leaderboard(store, split="all", cases=cases, n_boot=20, min_sample=1)
    assert text.count("baseline:longer") == 1
    assert compare_runs(store, swap1["run_id"], swap2["run_id"])["identical"] == len(cases)
    assert compare_runs(store, base["run_id"], swap1["run_id"])["shared_cases"] == len(cases)
    store.close()
