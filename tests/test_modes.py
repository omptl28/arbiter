"""Week 4 score modes: templates, strict parsing, judges, runs, and the score metrics."""

import json
import sqlite3

import numpy as np
import pytest
from scipy.stats import spearmanr

from arbiter import templates
from arbiter.config import DatasetConfig, JudgeConfig, RunConfig
from arbiter.data import scoresets
from arbiter.judges.baselines import BaselineJudge
from arbiter.judges.fake import FakeClient
from arbiter.judges.llm_judge import ScoreLLMJudge
from arbiter.metrics import scores as sm
from arbiter.orchestrator import compare_runs, run_benchmark
from arbiter.parsing import ParseError, parse_scores
from arbiter.store import ResultStore
from arbiter.types import HumanVote, Message, PairwiseCase, ScoreCase, Verdict

CRIT = scoresets.HELPSTEER2_CRITERIA


def sc(cid, group, answer="An answer.", turn=1, human=None, reference=(), dataset="helpsteer2"):
    conv = [Message("user", "Q1?"), Message("assistant", "first" if turn == 2 else answer)]
    if turn == 2:
        conv += [Message("user", "Q2?"), Message("assistant", answer)]
    return ScoreCase(case_id=cid, group_id=group, dataset=dataset, category="x", turn=turn, conversation=tuple(conv),
                     reference=tuple(reference), human_scores=tuple((human or {}).items()))


def reply(**scores):
    return json.dumps({"rationale": "Scripted.", "scores": scores})


# --- templates ----------------------------------------------------------------------
def test_pairwise_hash_is_unchanged_by_the_score_fields():
    assert templates.load("pairwise@v1").content_hash.startswith("d94eefbe027e")


def test_score_templates_are_locked_and_declare_their_scale():
    p, s, r = (templates.load(f"{t}@v1") for t in ("pointwise", "single", "reference"))
    assert p.criteria == CRIT and (p.scale_min, p.scale_max) == (0, 4)
    assert s.criteria == r.criteria == ("overall",) and (s.scale_min, s.scale_max) == (1, 10)
    assert r.mode == "reference" and s.mode == p.mode == "pointwise"


def test_render_score_turns_and_reference():
    t = templates.load("reference@v1")
    one = t.render_score(sc("a", 1, "It is 4.", reference=("4", "8")))[1][0]["content"]
    assert "It is 4." in one and "Q1?" in one and "\n4\n" in one and "8" not in one
    two = t.render_score(sc("b", 1, "It is 8.", turn=2, reference=("4", "8")))[1][0]["content"]
    assert "### User (turn 1):\nQ1?" in two and "### Assistant (turn 1):\nfirst" in two
    assert "Reference answer to user question 2:\n8" in two and "It is 8." in two
    assert two.count("It is 8.") == 1  # the judged answer isn't repeated in the history


# --- parsing --------------------------------------------------------------------------
def test_parse_scores_valid_and_whole_numbers():
    p = parse_scores(reply(overall=7.0), ("overall",), 1, 10)
    assert p.scores == {"overall": 7.0} and p.rationale == "Scripted."


@pytest.mark.parametrize("text,reason", [
    (reply(), "missing overall"),
    (reply(overall=7, extra=1), "unexpected extra"),
    (reply(overall=7.5), "whole number"),
    (reply(overall="7"), "whole number"),
    (reply(overall=True), "whole number"),
    (reply(overall=11), "from 1 to 10"),
    (json.dumps({"scores": {"overall": 3}}), "rationale"),
    ('{"rationale": "x", "scores": [3]}', "object"),
])
def test_parse_scores_rejects(text, reason):
    with pytest.raises(ParseError, match=reason):
        parse_scores(text, ("overall",), 1, 10)


# --- judges ------------------------------------------------------------------------------
def test_score_judge_repairs_then_scores():
    answers = iter(["not json", reply(overall=6)])
    j = ScoreLLMJudge(FakeClient(lambda s, m: next(answers)), templates.load("single@v1"))
    v = j.judge(sc("a", 1, dataset="mtbench_single"))
    assert v.status == "ok" and v.scores == {"overall": 6.0} and v.attempts == 2


def test_reference_judge_needs_a_reference():
    j = ScoreLLMJudge(FakeClient(lambda s, m: reply(overall=6)), templates.load("reference@v1"))
    assert j.judge(sc("a", 1)).status == "error"


def test_baselines_in_score_mode():
    assert BaselineJudge("longer").judge(sc("a", 1, "12345")).scores == {"length": 5.0}
    r = BaselineJudge("random").judge(sc("a", 1)).scores["random"]
    assert 0 <= r < 1 and r == BaselineJudge("random").judge(sc("a", 1)).scores["random"]
    with pytest.raises(ValueError):
        BaselineJudge("always_a").judge(sc("a", 1))


# --- runs --------------------------------------------------------------------------------
def _score_cfg(runtime, template="pointwise@v1", dataset="helpsteer2", kind="llm", probe=None):
    from arbiter.probes import ProbeConfig

    judge = JudgeConfig(kind=kind, provider="fake", model="fake-1", template=template, strategy="longer")
    return RunConfig("score-test", DatasetConfig(name=dataset, split="all"), judge, runtime,
                     ProbeConfig(kind=probe or "none"))


def test_score_run_stores_scores_and_reruns_from_cache(runtime):
    cases = [sc(f"c{i}", i // 2, f"answer {i}", human={c: i % 5 for c in CRIT}) for i in range(8)]
    fake = FakeClient(lambda s, m: reply(**{c: 3 for c in CRIT}))
    first = run_benchmark(_score_cfg(runtime), client=fake, cases=cases, dataset_hash="h", log=lambda m: None)
    again = run_benchmark(_score_cfg(runtime), client=fake, cases=cases, dataset_hash="h", log=lambda m: None)
    assert first["status"] == "complete" and fake.calls == 8  # the re-run was all cache hits
    store = ResultStore(runtime.results_db)
    assert all(v.scores == {c: 3.0 for c in CRIT} for v in store.verdicts(first["run_id"]))
    assert compare_runs(store, first["run_id"], again["run_id"])["identical"] == 8
    store.close()


def test_incompatible_setups_are_refused(runtime):
    cases = [sc("c0", 0)]
    with pytest.raises(ValueError, match="pairwise judging"):
        run_benchmark(_score_cfg(runtime, template="pairwise@v1"), client=FakeClient(), cases=cases,
                      dataset_hash="h", log=lambda m: None)
    with pytest.raises(ValueError, match="pairwise runs only"):
        run_benchmark(_score_cfg(runtime, probe="position"), client=FakeClient(), cases=cases,
                      dataset_hash="h", log=lambda m: None)


def test_old_database_gets_the_scores_column(tmp_path):
    db = tmp_path / "old.sqlite"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE verdicts (run_id TEXT, case_id TEXT, variant TEXT, status TEXT, verdict TEXT, "
                "confidence REAL, rationale TEXT, attempts INTEGER, cached INTEGER, input_tokens INTEGER, "
                "output_tokens INTEGER, cost_usd REAL, marginal_cost_usd REAL, latency_s REAL, cache_keys_json TEXT, "
                "error TEXT, raw_response TEXT, judged_at TEXT, PRIMARY KEY (run_id, case_id, variant))")
    con.commit()
    con.close()
    store = ResultStore(db)
    store.save_verdict("r", Verdict(case_id="x", scores={"overall": 5.0}))
    assert store.verdicts("r")[0].scores == {"overall": 5.0}
    store.close()


# --- metrics -------------------------------------------------------------------------------
def test_rank_measures_match_scipy_and_qwk_bounds():
    x = np.array([1, 2, 2, 3, 4, 0, 4, 3, 1, 2], float)
    y = np.array([0, 2, 3, 3, 4, 1, 3, 4, 1, 1], float)
    assert sm.spearman(x, y) == pytest.approx(spearmanr(x, y).statistic)
    assert sm.quadratic_weighted_kappa(x, x, 0, 4) == pytest.approx(1.0)
    assert sm.quadratic_weighted_kappa(x, 4 - x, 0, 4) < 0


def test_score_agreement_and_within_prompt_pairs():
    human = [3, 1, 4, 0, 2, 2]
    cases = {f"c{i}": sc(f"c{i}", i // 2, human={"helpfulness": h}) for i, h in enumerate(human)}
    v = [Verdict(case_id=f"c{i}", scores={"helpfulness": float(h)}) for i, h in enumerate(human)]
    a = sm.score_agreement(cases, v, "helpfulness", (0, 4), n_boot=50)
    assert a["spearman"]["point"] == pytest.approx(1.0) and a["exact"]["point"] == 1.0 and a["qwk"]["point"] == 1.0
    w = sm.within_prompt_pairs(cases, v, "helpfulness", n_boot=50)
    assert w["n_pairs"] == 2  # the third prompt is a human tie (2 vs 2) and is skipped
    assert w["accuracy_no_ties"]["point"] == 1.0 and w["judge_tie_share"] == 0.0
    flat = [Verdict(case_id=f"c{i}", scores={"overall": 2.0}) for i in range(6)]  # falls back to "overall"
    w2 = sm.within_prompt_pairs(cases, flat, "helpfulness", n_boot=50)
    assert w2["judge_tie_share"] == 1.0 and w2["accuracy_ties_half"]["point"] == 0.5


def test_derived_verdicts_and_win_rates():
    pc = PairwiseCase("p1", 101, 1, "reasoning", "gpt-4", "llama-13b", (), (),
                      (HumanVote("e1", "A"), HumanVote("e2", "tie")))
    pc2 = PairwiseCase("p2", 101, 1, "reasoning", "vicuna-13b-v1.2", "gpt-4", (), (), (HumanVote("e1", "B"),))
    key = sm.answer_key
    v = [Verdict(case_id=key(101, 1, "gpt-4"), scores={"overall": 9.0}),
         Verdict(case_id=key(101, 1, "llama-13b"), scores={"overall": 3.0}),
         Verdict(case_id=key(101, 1, "vicuna-13b-v1.2"), scores={"overall": 9.0})]
    d = {x.case_id: x.verdict for x in sm.derived_verdicts([pc, pc2], v)}
    assert d == {"p1": "A", "p2": "tie"}
    rates = sm.human_win_rates([pc, pc2])
    assert rates[key(101, 1, "gpt-4")][0] == pytest.approx((1 + 0.5 + 1) / 3)
    assert rates[key(101, 1, "llama-13b")][0] == pytest.approx(0.25)


def test_helpsteer_multi_turn_prompts_are_split_into_messages():
    msgs = scoresets.parse_helpsteer_prompt("Hi\n<extra_id_1>Assistant\nHello!\n<extra_id_1>User\nMore please")
    assert [(m.role, m.content) for m in msgs] == [("user", "Hi"), ("assistant", "Hello!"), ("user", "More please")]


@pytest.mark.skipif(not scoresets.HELPSTEER2_PATH.exists() or not scoresets.QUESTIONS_PATH.exists(),
                    reason="Week 4 data not downloaded")
def test_real_score_datasets():
    from arbiter.data import mtbench

    if not mtbench.PROCESSED_PATH.exists():
        pytest.skip("run `arbiter data fetch` first")
    hs = scoresets.load_helpsteer2("all")
    assert len(hs) == 1038 and len({c.group_id for c in hs}) == 519
    assert {c.split for c in hs if c.group_id == hs[0].group_id} == {hs[0].split}  # both responses, same split
    refs = scoresets.load_references()
    assert set(refs) == set(range(101, 131))
    assert refs[101] == (("You are in second place.", "Uncertain."), "human")  # human gold wins over GPT-4's
    assert refs[123][1] == "gpt-4"  # no human gold for this one
    single = scoresets.load_mtbench_single("test")
    assert len(single) == 672 and len(scoresets.load_mtbench_single("test", True)) == 252


@pytest.mark.skipif(not scoresets.QUESTIONS_PATH.exists(), reason="Week 4 data not downloaded")
def test_score_report_and_modes_table_on_real_data(runtime):
    """The length baseline scored one answer at a time must agree with experts exactly as the
    pairwise prefer-longer baseline does: same pairs, same rule (longer wins)."""
    from arbiter.data import mtbench
    from arbiter.report import agreement_stats
    from arbiter.metrics.agreement import judge_human_pairs
    from arbiter.score_report import build_score_report, modes_table

    if not mtbench.PROCESSED_PATH.exists():
        pytest.skip("run `arbiter data fetch` first")
    cfg = RunConfig("len", DatasetConfig(name="mtbench_reference", split="test", groups=3),
                    JudgeConfig(kind="baseline", strategy="longer"), runtime)
    rid = run_benchmark(cfg, log=lambda m: None)["run_id"]
    store = ResultStore(runtime.results_db)
    r = build_score_report(store, rid, n_boot=50)
    assert r["coverage"]["scored"] == r["coverage"]["cases_in_run"] == 36
    qids = {c.group_id for c in mtbench.select_groups(scoresets.load_mtbench_single("test", True), 3)}
    pair_ids = {c.case_id for c in mtbench.load_cases(split="test") if c.question_id in qids}
    assert r["pairwise_cases"] == len(pair_ids) > 0
    from arbiter.judges.baselines import BaselineJudge

    by_id = {c.case_id: c for c in mtbench.load_cases(split="test") if c.case_id in pair_ids}
    direct = agreement_stats(judge_human_pairs(by_id, [BaselineJudge("longer").judge(c) for c in by_id.values()]), 50)
    assert r["agreement"]["no_ties"]["accuracy"]["point"] == pytest.approx(direct["no_ties"]["accuracy"]["point"])
    assert "Judging modes compared" in modes_table(store, "test", n_boot=20)
    store.close()
