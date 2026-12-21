"""Free providers (Gemini free tier, local Ollama) and the free-only lock. No network."""

import dataclasses
import json
import urllib.error
from pathlib import Path
from types import SimpleNamespace

import pytest
from google.genai import errors

from arbiter.config import JudgeConfig, RunConfig, load_config
from arbiter.judges import build_client, build_judge, check_billing
from arbiter.judges.base import JudgeCallError, PaidProviderBlocked, QuotaExhaustedError
from arbiter.judges.fake import FakeClient, json_reply
from arbiter.judges.gemini_client import GeminiClient
from arbiter.judges.ollama_client import OllamaClient
from arbiter.judges.ratelimit import RateLimiter
from arbiter.orchestrator import run_benchmark
from arbiter.store import ResultStore

MSGS = [{"role": "user", "content": "Which is better?"}]


# --- free-only lock ----------------------------------------------------------------
def test_paid_client_is_blocked_by_default():
    class PaidClient(FakeClient):
        billing = "paid"

    with pytest.raises(PaidProviderBlocked, match="free-only"):
        check_billing(PaidClient(), allow_paid=False)
    check_billing(PaidClient(), allow_paid=True)  # explicit opt-in works


def test_client_without_billing_label_counts_as_paid():
    class Mystery:
        provider, model = "mystery", "m"

    with pytest.raises(PaidProviderBlocked):
        check_billing(Mystery(), allow_paid=False)


def test_free_clients_pass():
    for client in (FakeClient(), GeminiClient(sdk_client=object()), OllamaClient(transport=lambda *a: {})):
        check_billing(client, allow_paid=False)


def test_paid_run_never_starts_or_calls(fake_cfg, cases):
    calls = []

    class PaidSpy(FakeClient):
        billing = "paid"

        def complete(self, *a, **k):
            calls.append(1)
            return super().complete(*a, **k)

    with pytest.raises(PaidProviderBlocked):
        run_benchmark(fake_cfg, client=PaidSpy(), cases=cases, dataset_hash="h", log=lambda m: None)
    assert calls == []
    store = ResultStore(fake_cfg.runtime.results_db)
    assert store.list_runs() == []  # no run was even created
    store.close()


def test_every_shipped_llm_config_is_free_or_locked():
    for path in Path("configs").glob("*.toml"):
        cfg = load_config(path)
        assert cfg.runtime.allow_paid is False, f"{path} must keep the free-only lock on"
        if cfg.judge.kind == "llm":
            client = build_client(cfg.judge)
            if client.billing != "free":
                with pytest.raises(PaidProviderBlocked):
                    build_judge(cfg.judge, client=client, allow_paid=cfg.runtime.allow_paid)


# --- rate limiter ------------------------------------------------------------------
def test_rate_limiter_spaces_requests():
    t = [0.0]
    slept = []

    def sleep(s):
        slept.append(s)
        t[0] += s

    lim = RateLimiter(6, clock=lambda: t[0], sleep=sleep)  # one every 10 s
    for _ in range(3):
        lim.wait()
    assert slept == [10.0, 10.0]
    assert RateLimiter(0).interval == 0  # disabled


# --- Gemini ------------------------------------------------------------------------
def _gemini_response(text="{}", thought="", finish="STOP", prompt=1200, out=150, thoughts=400, block=None):
    parts = []
    if thought:
        parts.append(SimpleNamespace(text=thought, thought=True))
    parts.append(SimpleNamespace(text=text, thought=None))
    cand = SimpleNamespace(content=SimpleNamespace(parts=parts), finish_reason=SimpleNamespace(name=finish))
    return SimpleNamespace(
        candidates=[cand],
        prompt_feedback=SimpleNamespace(block_reason=block) if block else None,
        usage_metadata=SimpleNamespace(prompt_token_count=prompt, candidates_token_count=out, thoughts_token_count=thoughts),
        model_version="gemini-3.8-flash-001",
    )


class _FakeGenAI:
    """Stands in for genai.Client: records calls, plays back responses or errors."""

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.calls = []
        self.models = self

    def generate_content(self, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        o = self.outcomes.pop(0)
        if isinstance(o, Exception):
            raise o
        return o


def _err(code, message, details=None):
    return errors.APIError(code, {"error": {"code": code, "message": message, "status": "X", "details": details or []}})


def _client(sdk, **kw):
    slept = []
    c = GeminiClient(sdk_client=sdk, requests_per_minute=0, sleep=slept.append, **kw)
    return c, slept


def test_gemini_only_allows_free_tier_models():
    with pytest.raises(ValueError, match="free-tier"):
        GeminiClient(model="gemini-3.1-pro-preview")
    with pytest.raises(ValueError):
        GeminiClient(model="gemini-4-argon")


def test_gemini_request_shape_and_response_parsing():
    sdk = _FakeGenAI(_gemini_response(text=json_reply("B"), thought="secret reasoning"))
    client, _ = _client(sdk, thinking_level="medium", max_tokens=8192)
    msgs = [{"role": "user", "content": "q"}, {"role": "assistant", "content": "bad"}, {"role": "user", "content": "fix"}]
    r = client.complete("SYSTEM", msgs)

    call = sdk.calls[0]
    assert call["model"] == "gemini-3.8-flash"
    assert [c.role for c in call["contents"]] == ["user", "model", "user"]
    assert call["config"].system_instruction == "SYSTEM"
    assert call["config"].max_output_tokens == 8192
    assert call["config"].thinking_config.thinking_level.name == "MEDIUM"

    assert json.loads(r.text)["verdict"] == "B"  # thought part excluded from the reply
    assert "secret" not in r.text
    assert (r.input_tokens, r.output_tokens) == (1200, 550)  # thinking tokens counted
    assert r.cost_usd == 0.0 and r.stop_reason == "end_turn"
    assert r.model == "gemini-3.8-flash-001"


@pytest.mark.parametrize("finish,block,stop", [("SAFETY", None, "refusal"), ("STOP", "PROHIBITED", "refusal"),
                                               ("MAX_TOKENS", None, "max_tokens")])
def test_gemini_stop_reasons(finish, block, stop):
    client, _ = _client(_FakeGenAI(_gemini_response(finish=finish, block=block)))
    assert client.complete("s", MSGS).stop_reason == stop


def test_gemini_waits_out_per_minute_429_then_succeeds():
    per_minute = _err(429, "Resource exhausted", [{"quotaId": "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"},
                                                  {"retryDelay": "12s"}])
    sdk = _FakeGenAI(per_minute, _gemini_response(text=json_reply("A")))
    client, slept = _client(sdk)
    assert json.loads(client.complete("s", MSGS).text)["verdict"] == "A"
    assert slept == [12.0]


def test_gemini_daily_quota_stops_with_quota_error():
    daily = _err(429, "Quota exceeded", [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}])
    client, slept = _client(_FakeGenAI(daily))
    with pytest.raises(QuotaExhaustedError, match="Nothing was charged"):
        client.complete("s", MSGS)
    assert slept == []  # no pointless waiting


def test_gemini_zero_free_quota_is_treated_as_quota_error():
    client, _ = _client(_FakeGenAI(_err(429, "Quota exceeded for metric ..., limit: 0, model: x")))
    with pytest.raises(QuotaExhaustedError):
        client.complete("s", MSGS)


def test_gemini_retries_server_errors_then_gives_up():
    client, slept = _client(_FakeGenAI(*[_err(503, "overloaded")] * 3), max_retries=2)
    with pytest.raises(JudgeCallError, match="after 3 attempts"):
        client.complete("s", MSGS)
    assert len(slept) == 3


def test_gemini_bad_key_is_not_retried():
    client, slept = _client(_FakeGenAI(_err(400, "API key not valid. Please pass a valid API key.")))
    with pytest.raises(JudgeCallError, match="rejected the key"):
        client.complete("s", MSGS)
    assert slept == []


def test_gemini_reads_only_gemini_key_and_never_vertex(monkeypatch):
    import google.genai as genai

    captured = {}

    class Capture:
        def __init__(self, **kw):
            captured.update(kw)

    monkeypatch.setattr(genai, "Client", Capture)
    monkeypatch.setenv("GOOGLE_API_KEY", "billed-project-key")
    monkeypatch.setenv("GOOGLE_GENAI_USE_VERTEXAI", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "free-key")
    GeminiClient()._client()
    assert captured["api_key"] == "free-key"
    assert captured["vertexai"] is False and captured["enterprise"] is False
    assert captured["http_options"].retry_options.attempts == 1


def test_gemini_missing_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GOOGLE_API_KEY", "should-be-ignored")
    with pytest.raises(JudgeCallError, match="GEMINI_API_KEY"):
        GeminiClient(requests_per_minute=0).complete("s", MSGS)


# --- Ollama ------------------------------------------------------------------------
class _FakeOllama:
    def __init__(self, chat_reply=None, models=None, error=None):
        self.requests = []
        self.chat_reply = chat_reply or {"message": {"content": json_reply("A")}, "prompt_eval_count": 900,
                                         "eval_count": 120, "done_reason": "stop"}
        self.models = models if models is not None else [{"name": "qwen3.5:9b", "digest": "sha256:abc123"}]
        self.error = error

    def __call__(self, method, url, body, timeout):
        self.requests.append((method, url, body))
        if self.error:
            raise self.error
        if url.endswith("/api/tags"):
            return {"models": self.models}
        return self.chat_reply


@pytest.mark.parametrize("url", ["http://192.168.1.5:11434", "https://ollama.com", "http://example.com"])
def test_ollama_must_be_local(url):
    with pytest.raises(ValueError, match="this machine"):
        OllamaClient(base_url=url)


@pytest.mark.parametrize("model", ["gpt-oss:120b-cloud", "qwen3.6:cloud", "deepseek-v3-cloud"])
def test_ollama_cloud_models_refused(model):
    with pytest.raises(ValueError, match="cloud"):
        OllamaClient(model=model)


def test_ollama_request_and_response():
    t = _FakeOllama({"message": {"content": "<think>hmm</think>\n" + json_reply("B")}, "prompt_eval_count": 950,
                     "eval_count": 80, "done_reason": "stop"})
    c = OllamaClient(transport=t, num_ctx=10240, max_tokens=2048, seed=7, think=False)
    r = c.complete("SYS", MSGS)
    method, url, body = t.requests[-1]
    assert (method, url) == ("POST", "http://localhost:11434/api/chat")
    assert body["messages"][0] == {"role": "system", "content": "SYS"}
    assert body["stream"] is False and body["think"] is False
    assert body["options"] == {"temperature": 0.0, "seed": 7, "num_ctx": 10240, "num_predict": 2048}
    assert json.loads(r.text)["verdict"] == "B"  # think block stripped
    assert (r.input_tokens, r.output_tokens, r.cost_usd) == (950, 80, 0.0)


def test_ollama_identity_includes_weights_digest():
    c = OllamaClient(transport=_FakeOllama())
    assert c.identity()["digest"] == "sha256:abc123"
    other = OllamaClient(transport=_FakeOllama(models=[{"name": "qwen3.5:9b", "digest": "sha256:NEW"}]))
    assert other.identity() != c.identity()  # re-pulled weights = different cache key


def test_ollama_missing_model_message():
    c = OllamaClient(transport=_FakeOllama(models=[]))
    with pytest.raises(JudgeCallError, match="ollama pull qwen3.5:9b"):
        c.identity()


def test_ollama_not_running_message():
    c = OllamaClient(transport=_FakeOllama(error=urllib.error.URLError("Connection refused")))
    with pytest.raises(JudgeCallError, match="start_ollama.sh"):
        c.digest()


def test_ollama_refuses_prompt_that_might_be_truncated():
    t = _FakeOllama()
    c = OllamaClient(transport=t, num_ctx=4096, max_tokens=2048)
    with pytest.raises(JudgeCallError, match="num_ctx"):
        c.complete("s", [{"role": "user", "content": "x" * 10000}])  # ~3,334 tokens, < 1,024 left
    assert t.requests == []  # never sent


def test_ollama_long_prompt_gets_smaller_output_cap():
    t = _FakeOllama()
    c = OllamaClient(transport=t, num_ctx=10240, max_tokens=2048)
    c.complete("", [{"role": "user", "content": "x" * 25302}])  # ~8,434 tokens worst case
    assert t.requests[-1][2]["options"]["num_predict"] == 10240 - 8434
    c.complete("", MSGS)  # normal prompts keep the full cap
    assert t.requests[-1][2]["options"]["num_predict"] == 2048


def test_ollama_detects_server_side_truncation():
    t = _FakeOllama({"message": {"content": "{}"}, "prompt_eval_count": 8192, "eval_count": 1})
    with pytest.raises(JudgeCallError, match="truncated"):
        OllamaClient(transport=t, num_ctx=8192).complete("s", MSGS)


def test_ollama_length_stop():
    t = _FakeOllama({"message": {"content": "{"}, "prompt_eval_count": 10, "eval_count": 2048, "done_reason": "length"})
    assert OllamaClient(transport=t).complete("s", MSGS).stop_reason == "max_tokens"


# --- quota stop in the orchestrator ------------------------------------------------
def test_daily_quota_stops_run_cleanly_and_resume_finishes(fake_cfg, cases):
    class QuotaAfter(FakeClient):
        budget = 10

        def complete(self, system, messages, key_extra=None):
            if self.budget <= 0:
                raise QuotaExhaustedError("free quota used up")
            self.budget -= 1
            return super().complete(system, messages, key_extra)

    cfg = dataclasses.replace(fake_cfg, runtime=dataclasses.replace(fake_cfg.runtime, concurrency=1))
    client = QuotaAfter()
    first = run_benchmark(cfg, client=client, cases=cases, dataset_hash="h", log=lambda m: None)
    assert first["status"] == "incomplete" and first["quota_exhausted"]
    assert first["statuses"] == {"ok": 10}  # no fake "error" rows for unjudged cases
    assert first["remaining"] == len(cases) - 10

    client.budget = 10_000  # the next day
    resumed = run_benchmark(cfg, client=client, cases=cases, dataset_hash="h", log=lambda m: None, resume=first["run_id"])
    assert resumed["status"] == "complete" and resumed["judged_now"] == len(cases) - 10


def test_gemini_config_builds_free_client():
    cfg = JudgeConfig(provider="gemini", model="gemini-3.5-flash-lite", thinking_level="low", requests_per_minute=8)
    c = build_client(cfg)
    assert c.billing == "free" and c.identity()["thinking_level"] == "low"
    assert abs(c.limiter.interval - 7.5) < 1e-9


def test_missing_gemini_key_fails_before_a_run_exists(fake_cfg, cases, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    cfg = dataclasses.replace(fake_cfg, judge=dataclasses.replace(fake_cfg.judge, provider="gemini", model="gemini-3.8-flash"))
    with pytest.raises(JudgeCallError, match="GEMINI_API_KEY"):
        run_benchmark(cfg, cases=cases, dataset_hash="h", log=lambda m: None)
    store = ResultStore(cfg.runtime.results_db)
    assert store.list_runs() == []
    store.close()
