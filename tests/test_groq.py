"""Groq adapter tests. These run the real `groq` SDK against a fake network
(httpx.MockTransport), so nothing leaves the machine and no key is needed."""

import dataclasses
import json

import httpx
import pytest

from arbiter.config import JudgeConfig, load_config
from arbiter.judges import build_client, build_judge
from arbiter.judges.base import JudgeCallError, PaidProviderBlocked, QuotaExhaustedError
from arbiter.judges.fake import json_reply
from arbiter.judges.groq_client import BASE_URL, GroqClient
from arbiter.orchestrator import run_benchmark
from arbiter.store import ResultStore

MSGS = [{"role": "user", "content": "Which answer is better?"}]
FREE_HEADERS = {"x-ratelimit-limit-requests": "1000", "x-ratelimit-limit-tokens": "8000",
                "x-ratelimit-remaining-requests": "999", "x-ratelimit-remaining-tokens": "7000"}
PAID_HEADERS = {"x-ratelimit-limit-requests": "500000", "x-ratelimit-limit-tokens": "250000"}


def completion(content=None, finish="stop", prompt=1100, completion_tokens=400, model="openai/gpt-oss-120b"):
    return {
        "id": "chatcmpl-1", "object": "chat.completion", "created": 0, "model": model,
        "choices": [{"index": 0, "finish_reason": finish,
                     "message": {"role": "assistant", "content": content if content is not None else json_reply("A")}}],
        "usage": {"prompt_tokens": prompt, "completion_tokens": completion_tokens,
                  "total_tokens": prompt + completion_tokens},
    }


def rate_limited(message, retry_after=None, headers=None):
    h = dict(headers or FREE_HEADERS)
    if retry_after is not None:
        h["retry-after"] = str(retry_after)
    return httpx.Response(429, headers=h, json={"error": {"message": message, "type": "tokens",
                                                          "code": "rate_limit_exceeded"}})


class FakeGroqServer:
    """Plays back a list of httpx.Responses and records every request."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        r = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        return r

    def body(self, i=-1) -> dict:
        return json.loads(self.requests[i].content)


def ok(**kw):
    return httpx.Response(200, headers=FREE_HEADERS, json=completion(**kw))


def make(server, **kw):
    slept = []
    client = GroqClient(http_client=httpx.Client(transport=httpx.MockTransport(server)),
                        requests_per_minute=0, sleep=slept.append, **kw)
    return client, slept


# --- setup checks --------------------------------------------------------------
@pytest.mark.parametrize("model", ["llama-3.3-70b-versatile", "qwen/qwen3.8-27b", "moonshotai/kimi-k2-instruct-0905"])
def test_only_allowlisted_free_models(model):
    with pytest.raises(ValueError, match="free-plan list"):
        GroqClient(model=model)


def test_max_tokens_must_fit_free_tpm():
    with pytest.raises(ValueError, match="tokens/minute"):
        GroqClient(max_tokens=8000)


def test_billing_label_and_identity():
    c = GroqClient(reasoning_effort="medium", seed=3)
    assert c.billing == "free"
    assert c.identity() == {"provider": "groq", "model": "openai/gpt-oss-120b", "max_tokens": 2500,
                            "reasoning_effort": "medium", "temperature": 0.0, "seed": 3}


def test_missing_key_preflight(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(JudgeCallError, match="GROQ_API_KEY"):
        GroqClient().preflight()


# --- request and response --------------------------------------------------------
def test_request_shape(monkeypatch):
    monkeypatch.setenv("GROQ_BASE_URL", "https://evil.example.com")  # must be ignored
    server = FakeGroqServer(ok())
    client, _ = make(server, reasoning_effort="low", seed=7)
    client.complete("SYSTEM", MSGS)

    req = server.requests[0]
    assert str(req.url) == f"{BASE_URL}/openai/v1/chat/completions"
    body = server.body()
    assert body["model"] == "openai/gpt-oss-120b"
    assert body["messages"][0] == {"role": "system", "content": "SYSTEM"}
    assert body["messages"][1:] == MSGS
    assert body["max_completion_tokens"] == 2500
    assert body["temperature"] == 0.0 and body["seed"] == 7
    assert body["reasoning_effort"] == "low" and body["include_reasoning"] is False
    assert "service_tier" not in body  # flex / performance tiers are paid features


def test_uses_groq_api_key(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_free_key")
    server = FakeGroqServer(ok())
    client = GroqClient(http_client=httpx.Client(transport=httpx.MockTransport(server)), requests_per_minute=0)
    client.complete("s", MSGS)
    assert server.requests[0].headers["authorization"] == "Bearer gsk_free_key"


def test_response_parsing():
    client, _ = make(FakeGroqServer(ok(content=json_reply("B"), prompt=1200, completion_tokens=350)))
    r = client.complete("s", MSGS)
    assert json.loads(r.text)["verdict"] == "B"
    assert (r.input_tokens, r.output_tokens, r.cost_usd) == (1200, 350, 0.0)
    assert r.stop_reason == "end_turn" and r.model == "openai/gpt-oss-120b"


@pytest.mark.parametrize("finish,stop", [("length", "max_tokens"), ("content_filter", "refusal")])
def test_finish_reasons(finish, stop):
    client, _ = make(FakeGroqServer(ok(finish=finish)))
    assert client.complete("s", MSGS).stop_reason == stop


def test_oversized_request_refused_before_sending():
    server = FakeGroqServer(ok())
    client, _ = make(server)
    with pytest.raises(JudgeCallError, match="tokens/minute"):
        client.complete("s", [{"role": "user", "content": "x" * 25_000}])
    assert server.requests == []


# --- paid-plan tripwire --------------------------------------------------------------
def test_paid_plan_headers_stop_everything():
    server = FakeGroqServer(httpx.Response(200, headers=PAID_HEADERS, json=completion()))
    client, _ = make(server)
    with pytest.raises(PaidProviderBlocked, match="paid plan"):
        client.complete("s", MSGS)
    with pytest.raises(PaidProviderBlocked):
        client.complete("s", MSGS)  # second call refused without sending
    assert len(server.requests) == 1


def test_paid_plan_headers_on_a_429_also_stop():
    server = FakeGroqServer(rate_limited("Rate limit reached ... tokens per minute (TPM)", 2, headers=PAID_HEADERS))
    client, _ = make(server)
    with pytest.raises(PaidProviderBlocked):
        client.complete("s", MSGS)


def test_missing_headers_do_not_trip():
    client, _ = make(FakeGroqServer(httpx.Response(200, json=completion())))
    assert client.complete("s", MSGS).text


# --- rate limits and errors ------------------------------------------------------------
def test_per_minute_429_waits_retry_after():
    server = FakeGroqServer(rate_limited("Rate limit reached for model on tokens per minute (TPM): Limit 8000", 7), ok())
    client, slept = make(server)
    assert client.complete("s", MSGS).text
    assert slept == [7.0] and len(server.requests) == 2


def test_daily_limit_raises_quota_error():
    msg = ("Rate limit reached for model `openai/gpt-oss-120b` on tokens per day (TPD): Limit 200000, "
           "Used 199500, Requested 1500. Please try again in 10m48s.")
    client, slept = make(FakeGroqServer(rate_limited(msg, 648)))
    with pytest.raises(QuotaExhaustedError, match="10m48s"):
        client.complete("s", MSGS)
    assert slept == []


def test_requests_per_day_limit_raises_quota_error():
    client, _ = make(FakeGroqServer(rate_limited("Rate limit reached ... on requests per day (RPD): Limit 1000")))
    with pytest.raises(QuotaExhaustedError):
        client.complete("s", MSGS)


def test_bad_key_not_retried():
    server = FakeGroqServer(httpx.Response(401, json={"error": {"message": "Invalid API Key"}}))
    client, slept = make(server)
    with pytest.raises(JudgeCallError, match="rejected the key"):
        client.complete("s", MSGS)
    assert len(server.requests) == 1 and slept == []


def test_413_request_too_large():
    client, _ = make(FakeGroqServer(httpx.Response(413, json={"error": {"message": "Request too large"}})))
    with pytest.raises(JudgeCallError, match="too large"):
        client.complete("s", MSGS)


def test_server_errors_retried_then_give_up():
    server = FakeGroqServer(httpx.Response(503, json={"error": {"message": "overloaded"}}))
    client, slept = make(server, max_retries=2)
    with pytest.raises(JudgeCallError, match="after 3 attempts"):
        client.complete("s", MSGS)
    assert len(server.requests) == 3 and len(slept) == 3


# --- config and orchestrator ------------------------------------------------------------
def test_shipped_groq_config():
    cfg = load_config("configs/groq_gptoss120b.toml")
    c = build_client(cfg.judge)
    assert isinstance(c, GroqClient) and c.billing == "free"
    assert cfg.runtime.allow_paid is False
    assert abs(c.limiter.interval - 15.0) < 1e-9  # 4 per minute


def test_tripwire_mid_run_stops_the_run(fake_cfg, cases):
    server = FakeGroqServer(ok(), ok(), httpx.Response(200, headers=PAID_HEADERS, json=completion()))
    client, _ = make(server)
    cfg = dataclasses.replace(fake_cfg, runtime=dataclasses.replace(fake_cfg.runtime, concurrency=1))
    res = run_benchmark(cfg, client=client, cases=cases, dataset_hash="h", log=lambda m: None)
    assert res["aborted"] and res["status"] == "incomplete"
    assert res["statuses"] == {"ok": 2}  # nothing after the tripwire
    assert len(server.requests) == 3  # the tripwire response was the last request sent


def test_missing_groq_key_fails_before_run(fake_cfg, cases, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    cfg = dataclasses.replace(fake_cfg, judge=dataclasses.replace(fake_cfg.judge, provider="groq",
                                                                  model="openai/gpt-oss-120b", max_tokens=2500))
    with pytest.raises(JudgeCallError, match="GROQ_API_KEY"):
        run_benchmark(cfg, cases=cases, dataset_hash="h", log=lambda m: None)
    store = ResultStore(cfg.runtime.results_db)
    assert store.list_runs() == []
    store.close()
