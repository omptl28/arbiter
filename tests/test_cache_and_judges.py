import pytest

from arbiter import templates
from arbiter.cache import CachedClient, JudgeCache, cache_key
from arbiter.judges.base import JudgeCallError
from arbiter.judges.baselines import BaselineJudge
from arbiter.judges.fake import FakeClient, json_reply
from arbiter.judges.llm_judge import PairwiseLLMJudge
from arbiter.types import ModelResponse

MSGS = [{"role": "user", "content": "hello"}]
IDENT = {"provider": "groq", "model": "openai/gpt-oss-120b", "max_tokens": 100, "reasoning_effort": "low"}


# --- cache key -----------------------------------------------------------------
def test_cache_key_is_stable_and_order_insensitive():
    k1 = cache_key(IDENT, "sys", MSGS, {"template": "pairwise@v1", "template_hash": "abc"})
    k2 = cache_key(dict(reversed(list(IDENT.items()))), "sys", MSGS, {"template_hash": "abc", "template": "pairwise@v1"})
    assert k1 == k2 and len(k1) == 64


@pytest.mark.parametrize(
    "change",
    [
        lambda i, s, m, e: ({**i, "model": "openai/gpt-oss-20b"}, s, m, e),
        lambda i, s, m, e: ({**i, "max_tokens": 200}, s, m, e),
        lambda i, s, m, e: ({**i, "reasoning_effort": "high"}, s, m, e),
        lambda i, s, m, e: (i, s + " ", m, e),
        lambda i, s, m, e: (i, s, [{"role": "user", "content": "hello!"}], e),
        lambda i, s, m, e: (i, s, m, {**e, "template_hash": "def"}),
    ],
    ids=["model", "max_tokens", "reasoning_effort", "system", "messages", "template"],
)
def test_cache_key_changes_when_anything_output_relevant_changes(change):
    base = (IDENT, "sys", MSGS, {"template": "pairwise@v1", "template_hash": "abc"})
    assert cache_key(*base) != cache_key(*change(*base))


def test_cached_client_hits_after_first_call(tmp_path):
    cache = JudgeCache(tmp_path / "c.sqlite")
    fake = FakeClient()
    client = CachedClient(fake, cache)
    r1 = client.complete("sys", MSGS)
    r2 = client.complete("sys", MSGS)
    assert fake.calls == 1
    assert not r1.cached and r2.cached
    assert r1.text == r2.text and r1.cache_key == r2.cache_key
    assert (cache.hits, cache.misses) == (1, 1)


def test_cache_persists_across_instances(tmp_path):
    fake = FakeClient()
    CachedClient(fake, JudgeCache(tmp_path / "c.sqlite")).complete("sys", MSGS)
    again = CachedClient(fake, JudgeCache(tmp_path / "c.sqlite")).complete("sys", MSGS)
    assert again.cached and fake.calls == 1


def test_failed_calls_are_not_cached(tmp_path):
    class Flaky(FakeClient):
        def complete(self, system, messages, key_extra=None):
            self.calls += 1
            if self.calls == 1:
                raise JudgeCallError("503")
            return super().complete(system, messages, key_extra)

    flaky = Flaky()
    client = CachedClient(flaky, JudgeCache(tmp_path / "c.sqlite"))
    with pytest.raises(JudgeCallError):
        client.complete("sys", MSGS)
    assert not client.complete("sys", MSGS).cached  # second try really called the model


# --- LLM judge -------------------------------------------------------------------
@pytest.fixture
def tmpl():
    return templates.load("pairwise@v1")


def test_llm_judge_ok(cases, tmpl):
    v = PairwiseLLMJudge(FakeClient(lambda s, m: json_reply("B", 0.7)), tmpl).judge(cases[0])
    assert (v.status, v.verdict, v.confidence, v.attempts) == ("ok", "B", 0.7, 1)
    assert v.marginal_cost_usd == pytest.approx(0.01)


def test_llm_judge_repairs_a_bad_reply(cases, tmpl, tmp_path):
    replies = iter(["Assistant A is better.", json_reply("A")])
    fake = FakeClient(lambda s, m: next(replies))
    judge = PairwiseLLMJudge(CachedClient(fake, JudgeCache(tmp_path / "c.sqlite")), tmpl)
    v = judge.judge(cases[0])
    assert (v.status, v.verdict, v.attempts) == ("ok", "A", 2)
    assert len(set(v.cache_keys)) == 2  # the repair turn is its own cache entry


def test_repair_message_includes_previous_reply(cases, tmpl):
    seen = []

    def responder(system, messages):
        seen.append(messages)
        return "nope" if len(seen) == 1 else json_reply("A")

    PairwiseLLMJudge(FakeClient(responder), tmpl).judge(cases[0])
    second = seen[1]
    assert second[-2] == {"role": "assistant", "content": "nope"}
    assert "could not be used" in second[-1]["content"]


def test_llm_judge_gives_up_after_retries(cases, tmpl):
    fake = FakeClient(lambda s, m: "never JSON")
    v = PairwiseLLMJudge(fake, tmpl, max_parse_retries=2).judge(cases[0])
    assert v.status == "parse_failed" and v.verdict is None
    assert v.attempts == 3 and fake.calls == 3


def test_llm_judge_records_refusal(cases, tmpl):
    class Refuser(FakeClient):
        def complete(self, system, messages, key_extra=None):
            r = super().complete(system, messages, key_extra)
            r.stop_reason, r.text = "refusal", ""
            return r

    v = PairwiseLLMJudge(Refuser(), tmpl).judge(cases[0])
    assert v.status == "refused" and v.attempts == 1


def test_llm_judge_records_api_error(cases, tmpl):
    class Down(FakeClient):
        def complete(self, system, messages, key_extra=None):
            raise JudgeCallError("connection error")

    v = PairwiseLLMJudge(Down(), tmpl).judge(cases[0])
    assert v.status == "error" and "connection" in v.error


def test_cached_rerun_costs_nothing(cases, tmpl, tmp_path):
    fake = FakeClient()
    judge = PairwiseLLMJudge(CachedClient(fake, JudgeCache(tmp_path / "c.sqlite")), tmpl)
    first = [judge.judge(c) for c in cases]
    second = [judge.judge(c) for c in cases]
    assert fake.calls == len(cases)
    assert all(v.cached and v.marginal_cost_usd == 0 for v in second)
    assert [v.verdict for v in first] == [v.verdict for v in second]
    assert sum(v.cost_usd for v in second) == pytest.approx(sum(v.cost_usd for v in first))


# --- baselines -------------------------------------------------------------------
def test_baselines(cases):
    assert all(BaselineJudge("always_a").judge(c).verdict == "A" for c in cases)
    r1 = [BaselineJudge("random", seed=1).judge(c).verdict for c in cases]
    r2 = [BaselineJudge("random", seed=1).judge(c).verdict for c in cases]
    assert r1 == r2
    c = cases[0]
    longer = "A" if len(c.answer("A")) > len(c.answer("B")) else ("B" if len(c.answer("B")) > len(c.answer("A")) else "tie")
    assert BaselineJudge("longer").judge(c).verdict == longer
    with pytest.raises(ValueError):
        BaselineJudge("oracle")


def test_model_response_defaults():
    assert ModelResponse(text="x").cached is False
