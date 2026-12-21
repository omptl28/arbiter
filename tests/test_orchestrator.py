"""End-to-end: config -> orchestrator -> cache -> judge -> store -> report."""

import dataclasses
from pathlib import Path

import pytest

from arbiter.config import DatasetConfig, JudgeConfig, RunConfig, load_config
from arbiter.judges.base import JudgeCallError
from arbiter.judges.fake import FakeClient, json_reply
from arbiter.orchestrator import compare_runs, run_benchmark
from arbiter.report import build_report, leaderboard, render_markdown
from arbiter.store import ResultStore

DS_HASH = "test-dataset-hash"


def _quiet(_msg):
    pass


def _agreeing_responder(cases):
    """A fake judge that answers with each case's first human vote."""
    truth = {c.answer("A") + "|" + c.answer("B"): c.human_votes[0].label for c in cases}

    def responder(system, messages):
        text = messages[0]["content"]
        for key, label in truth.items():
            a, b = key.split("|")
            if a in text and b in text:
                return json_reply(label, 0.9)
        return json_reply("tie", 0.5)

    return responder


def _run(cfg, cases, client, **kw):
    return run_benchmark(cfg, client=client, cases=cases, dataset_hash=DS_HASH, log=_quiet, **kw)


def test_end_to_end_then_free_identical_rerun(fake_cfg, cases):
    fake = FakeClient(_agreeing_responder(cases))
    first = _run(fake_cfg, cases, fake)
    assert first["status"] == "complete"
    assert first["statuses"] == {"ok": len(cases)}
    assert first["cache_misses"] == len(cases) and first["marginal_cost_usd"] > 0

    calls_before = fake.calls
    second = _run(fake_cfg, cases, fake)
    assert fake.calls == calls_before  # zero model calls
    assert second["cache_hits"] == len(cases) and second["marginal_cost_usd"] == 0

    store = ResultStore(fake_cfg.runtime.results_db)
    cmp = compare_runs(store, first["run_id"], second["run_id"])
    assert cmp["different"] == 0 and cmp["identical"] == len(cases)
    assert cmp["cached_share_b"] == 1.0

    r1 = build_report(store, first["run_id"], cases, n_boot=200)
    r2 = build_report(store, second["run_id"], cases, n_boot=200)
    assert r1["agreement"] == r2["agreement"]  # numbers reproduce exactly
    assert r2["cost"]["marginal_cost_usd"] == 0
    assert r1["cost"]["total_cost_usd"] == pytest.approx(r2["cost"]["total_cost_usd"])
    md = render_markdown(r1)
    assert "Judge-human agreement" in md and "Cohen's kappa" in md
    store.close()


def test_resume_finishes_only_missing_cases(fake_cfg, cases):
    # Two questions in the middle of the run fail (a transient outage), the rest succeed.
    broken = {f"Question {cases[10].question_id}\n", f"Question {cases[30].question_id}\n"}

    class SometimesDown(FakeClient):
        down = True

        def complete(self, system, messages, key_extra=None):
            if self.down and any(b in messages[0]["content"] for b in broken):
                raise JudgeCallError("503 overloaded")
            return super().complete(system, messages, key_extra)

    client = SometimesDown()
    first = _run(fake_cfg, cases, client)
    assert first["status"] == "incomplete"
    assert first["statuses"].get("error", 0) >= 1

    client.down = False
    calls_before = client.calls
    resumed = _run(fake_cfg, cases, client, resume=first["run_id"])
    assert resumed["status"] == "complete"
    assert resumed["judged_now"] == first["statuses"]["error"]
    assert client.calls - calls_before == resumed["cache_misses"]


def test_resume_with_different_config_is_refused(fake_cfg, cases):
    first = _run(fake_cfg, cases, FakeClient())
    other = dataclasses.replace(fake_cfg, judge=dataclasses.replace(fake_cfg.judge, max_parse_retries=0))
    with pytest.raises(ValueError, match="different config"):
        _run(other, cases, FakeClient(), resume=first["run_id"])


def test_fingerprint_ignores_runtime_but_not_judge(fake_cfg):
    from arbiter.judges import build_judge

    desc = build_judge(fake_cfg.judge).describe()
    moved = dataclasses.replace(fake_cfg, runtime=dataclasses.replace(fake_cfg.runtime, concurrency=1))
    assert moved.fingerprint("d", desc) == fake_cfg.fingerprint("d", desc)
    other = build_judge(dataclasses.replace(fake_cfg.judge, model="x")).describe()
    assert fake_cfg.fingerprint("d", other) != fake_cfg.fingerprint("d", desc)
    assert fake_cfg.fingerprint("d2", desc) != fake_cfg.fingerprint("d", desc)
    sampled = dataclasses.replace(fake_cfg, dataset=dataclasses.replace(fake_cfg.dataset, limit=5))
    assert sampled.fingerprint("d", desc) != fake_cfg.fingerprint("d", desc)


def test_baseline_run_and_leaderboard(runtime, cases):
    for strategy in ("random", "always_a", "longer"):
        cfg = RunConfig(f"b-{strategy}", DatasetConfig(split="all"), JudgeConfig(kind="baseline", strategy=strategy), runtime)
        assert _run(cfg, cases, None)["status"] == "complete"
    store = ResultStore(runtime.results_db)
    text = leaderboard(store, split="all", cases=cases, n_boot=100)
    store.close()
    for name in ("baseline:random", "baseline:always_a", "baseline:longer"):
        assert name in text


def test_leaderboard_keeps_samples_apart(runtime, cases):
    full = RunConfig("b-longer", DatasetConfig(split="all"), JudgeConfig(kind="baseline", strategy="longer"), runtime)
    sample = RunConfig("b-random", DatasetConfig(split="all", limit=10),
                       JudgeConfig(kind="baseline", strategy="random"), runtime)
    _run(full, cases, None)
    _run(sample, cases[:10], None)
    store = ResultStore(runtime.results_db)
    text = leaderboard(store, split="all", cases=cases, n_boot=50, min_sample=5)
    store.close()
    main, rest = text.split("## Sample: 10 cases")
    assert f"## Full comparison: {len(cases)} cases" in main and "baseline:longer" in main
    assert "baseline:random" not in main and "baseline:random" in rest


def test_shipped_configs_load():
    for path in Path("configs").glob("*.toml"):
        cfg = load_config(path)
        assert cfg.judge.kind in ("llm", "baseline")
        assert cfg.dataset.split in ("dev", "test", "all")


def test_unknown_config_section_is_rejected(tmp_path):
    p = tmp_path / "bad.toml"
    p.write_text('name = "x"\n[judges]\nkind = "llm"\n')
    with pytest.raises(ValueError, match="unknown config section"):
        load_config(p)


def test_run_stops_early_when_every_call_fails(fake_cfg, cases):
    class Dead(FakeClient):
        def complete(self, system, messages, key_extra=None):
            raise JudgeCallError("no credentials found")

    cfg = dataclasses.replace(fake_cfg, runtime=dataclasses.replace(fake_cfg.runtime, concurrency=1))
    res = _run(cfg, cases, Dead())
    assert res["aborted"] and res["status"] == "incomplete"
    assert res["judged_now"] == 5 < len(cases)
    assert "credentials" in res["first_error"]
