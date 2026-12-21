"""Week 5: panel voting rules, paired comparisons, cost accounting and the frontier chart."""

import xml.dom.minidom

import pytest

from arbiter import costs, pricing
from arbiter.config import DatasetConfig, JudgeConfig, RunConfig
from arbiter.metrics import panel as pm
from arbiter.orchestrator import run_benchmark
from arbiter.plots import frontier_svg
from arbiter.types import Verdict


def V(cid, label, conf=0.9, **kw):
    return Verdict(case_id=cid, verdict=label, confidence=conf, **kw)


# --- voting rules ------------------------------------------------------------------------------
@pytest.mark.parametrize("labels,expected", [
    (["A", "A", "B"], "A"), (["A", "B", "tie"], "tie"), (["B", "B", "B"], "B"),
    (["A", "B"], "tie"), (["A", "A"], "A"), (["A", "tie"], "tie"), (["tie", "tie", "A"], "tie"),
])
def test_majority_label(labels, expected):
    assert pm.majority_label(labels) == expected


def test_confidence_weighted_vote():
    assert pm.confidence_label([("A", 0.6), ("A", 0.6), ("B", 0.99)]) == "A"
    assert pm.confidence_label([("A", 0.55), ("B", 0.95)]) == "B"  # unlike majority, which would say tie
    assert pm.confidence_label([("A", 0.7), ("B", 0.7)]) == "tie"


def test_panel_verdicts_confidence_is_agreement_share_and_skips_missing():
    members = {"j1": {"c1": V("c1", "A"), "c2": V("c2", "B")},
               "j2": {"c1": V("c1", "A"), "c2": V("c2", "A")},
               "j3": {"c1": V("c1", "B")}}  # j3 has no verdict for c2
    pv = pm.panel_verdicts(members, ["c1", "c2", "c3"])
    assert pv["c1"].verdict == "A" and pv["c1"].confidence == pytest.approx(2 / 3)
    assert pv["c2"].verdict == "tie" and pv["c2"].confidence == 0.0  # two members split: tie, nobody said tie
    assert "c3" not in pv
    with pytest.raises(ValueError):
        pm.panel_verdicts(members, ["c1"], rule="median")


def test_two_order_panel_is_agree_or_tie():
    base = {"c1": V("c1", "A"), "c2": V("c2", "B")}
    swapped_back = {"c1": V("c1", "A"), "c2": V("c2", "A")}
    two = pm.two_order_verdicts(base, swapped_back)
    assert two["c1"].verdict == "A" and two["c2"].verdict == "tie"


# --- paired comparisons --------------------------------------------------------------------------
def test_accuracy_and_paired_difference_by_hand(cases):
    pc = {c.case_id: c for c in cases}
    ids = sorted(pc)
    always_a = {c: V(c, "A") for c in ids}
    always_tie = {c: V(c, "tie") for c in ids}
    votes = [hv.label for c in ids for hv in pc[c].human_votes]
    decided = [x for x in votes if x != "tie"]
    acc_a = pm.accuracy_ci(pc, always_a, ids, "with_ties", n_boot=50)
    assert acc_a["point"] == pytest.approx(votes.count("A") / len(votes)) and acc_a["n_votes"] == len(votes)
    ed = pm.accuracy_ci(pc, always_a, ids, "expert_decided", n_boot=50)
    assert ed["point"] == pytest.approx(decided.count("A") / len(decided))
    # a judge tie never matches an expert-decided vote
    assert pm.accuracy_ci(pc, always_tie, ids, "expert_decided", n_boot=50)["point"] == 0.0
    d = pm.paired_difference(pc, always_a, always_tie, ids, "with_ties", n_boot=50)
    assert d["point"] == pytest.approx((votes.count("A") - votes.count("tie")) / len(votes))
    same = pm.paired_difference(pc, always_a, always_a, ids, "with_ties", n_boot=50)
    assert same["point"] == 0.0 and same["lo"] == 0.0 and same["hi"] == 0.0


def test_unanimity(cases):
    pc = {c.case_id: c for c in cases}
    ids = sorted(pc)
    members = {"j1": {c: V(c, "A") for c in ids}, "j2": {c: V(c, "A") for c in ids},
               "j3": {c: V(c, "A" if i % 2 else "B") for i, c in enumerate(ids)}}
    u = pm.unanimity(pc, pm.panel_verdicts(members, ids), ids, n_boot=50)
    assert u["n_unanimous"] == sum(1 for i, _ in enumerate(ids) if i % 2)
    assert 0 < u["share_unanimous"] < 1 and u["accuracy_unanimous"] is not None


# --- cost accounting -----------------------------------------------------------------------------
def test_list_prices_are_separate_from_the_free_only_lock():
    assert pricing.list_price_usd("ollama:qwen3.5:9b", 10**6, 10**6) == 0.0
    assert pricing.list_price_usd("someone:unknown", 10**6, 10**6) is None
    p_in, p_out, _ = pricing.LIST_PRICES["groq:openai/gpt-oss-120b"]
    assert pricing.list_price_usd("groq:openai/gpt-oss-120b", 2 * 10**6, 10**6) == pytest.approx(2 * p_in + p_out)
    # having a list price doesn't change billing: these clients still count as free
    from arbiter.judges.gemini_client import GeminiClient
    from arbiter.judges.groq_client import GroqClient
    assert GroqClient.billing == "free" and GeminiClient.billing == "free"


def test_judgment_costs_and_latency():
    vs = [Verdict(case_id=f"c{i}", input_tokens=1000, output_tokens=200, attempts=1 + (i == 0)) for i in range(4)]
    c = costs.judgment_costs("gemini:gemini-3.5-flash-lite", vs)
    p_in, p_out, _ = pricing.LIST_PRICES["gemini:gemini-3.5-flash-lite"]
    assert c["input_tokens_per_judgment"] == 1000 and c["attempts_per_judgment"] == 1.25
    assert c["list_usd_per_1k"] == pytest.approx(1000 * (1000 * p_in + 200 * p_out) / 1e6)
    assert c["recorded_usd"] == 0.0
    st = costs.latency_stats([1.0, 2.0, 3.0, 4.0, 100.0])
    assert st["p50_s"] == 3.0 and st["p95_s"] > 4.0 and st["n_fresh"] == 5


# --- end to end on a temporary store ---------------------------------------------------------------
def test_panel_report_end_to_end(runtime, cases, monkeypatch):
    from arbiter import panel_report

    for model in ("fake-a", "fake-b", "fake-c"):
        cfg = RunConfig(f"p-{model}", DatasetConfig(split="all"),
                        JudgeConfig(kind="llm", provider="fake", model=model, template="pairwise@v1"), runtime)
        run_benchmark(cfg, cases=cases, dataset_hash="h", log=lambda m: None)
    monkeypatch.setattr(panel_report.mtbench, "load_cases", lambda split=None: cases)
    from arbiter.store import ResultStore

    store = ResultStore(runtime.results_db)
    r = panel_report.build_panel_report(store, "all", n_boot=50)
    store.close()
    assert len(r["judges"]) == 3 and r["n_common"] == len(cases)
    kinds = [x["kind"] for x in r["rows"]]
    assert kinds.count("single") == 3 and "panel-majority" in kinds and "panel-confidence" in kinds
    assert r["best_single"] in {x["name"] for x in r["rows"] if x["kind"] == "single"}
    assert all("vs_best" in x for x in r["rows"] if x["name"] != r["best_single"])
    assert all(x["calls_per_case"] == len(x["members"]) for x in r["rows"])
    md = panel_report.render_panel_markdown(r)
    assert "Each panel minus the best single judge" in md and "Cost accounting" in md


def test_frontier_svg():
    ci = {"point": 0.8, "lo": 0.7, "hi": 0.9}
    svg = frontier_svg([("Qwen", 0.0, ci, "single"), ("A + B", 1.4, ci, "panel-majority"),
                        ("Gemini & co", 1.2, {"point": 0.85, "lo": 0.8, "hi": 0.9}, "single")], "T <1>", "sub")
    doc = xml.dom.minidom.parseString(svg)
    assert doc.documentElement.tagName == "svg" and "&amp;" in svg and "&lt;1&gt;" in svg
    assert svg.count("<title>") == 3 and "prefers-color-scheme: dark" in svg
    with pytest.raises(ValueError):
        frontier_svg([], "empty")
