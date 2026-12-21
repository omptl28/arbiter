"""Groq adapter, free plan only (official `groq` SDK). Default judge: openai/gpt-oss-120b.

Why gpt-oss-120b: a strong open-weight reasoning model with fixed public weights
(anyone can reproduce the judge), and it's from OpenAI, whose GPT-4 and
GPT-3.5 are in MT-Bench, so Week 3 can test self-preference.

How this stays free:
- Groq's Free plan has no payment method, so it cannot be charged. Charges are
  only possible after upgrading to the Developer plan and adding a card. The
  one rule: never upgrade the account the key belongs to.
- The key is read from GROQ_API_KEY and passed in explicitly. The address is
  pinned to https://api.groq.com; the SDK would otherwise follow a
  GROQ_BASE_URL environment variable.
- Only production models with known free limits are allowed (FREE_PLAN_LIMITS).
- Paid-plan tripwire. Every Groq response says what the account's limits are
  (x-ratelimit-limit-requests = requests/day, x-ratelimit-limit-tokens =
  tokens/minute). A free key shows the free numbers (1,000 and 8,000 for
  gpt-oss-120b). If a response shows limits far above that, the account has
  been upgraded, so the adapter refuses that reply and every later call. If the
  account were ever upgraded, the most it could spend before stopping is that
  one request (a fraction of a cent). If Groq ever raises the free limits, the
  tripwire errs on the safe side: it blocks, it never spends.
- No `service_tier` is sent. The default is the standard tier; flex and
  performance tiers are paid features.
- When a daily limit (requests/day or tokens/day) runs out, Groq returns 429
  "...per day...". We raise QuotaExhaustedError: the run stops cleanly and
  `--resume` continues later. Groq's daily window is rolling, and its message
  says how long to wait.

Throughput reality: the free plan allows 200,000 tokens/day and 8,000
tokens/minute. A judged case is about 1,500 tokens, so expect about 130 cases a
day and about 4 a minute. The limiter is set to 4 requests a minute.

Determinism: Groq accepts temperature and seed, so we send temperature 0 and a
fixed seed. Both are in the cache key.

Reasoning: gpt-oss reasons before answering; `reasoning_effort` (low |
medium | high) sets how much. Reasoning tokens count toward completion tokens
and the daily token budget, so the default is "low". `include_reasoning=False`
keeps the reasoning out of the reply text.
"""

from __future__ import annotations

import os
import re
import threading
import time
from typing import Callable

from arbiter.judges.base import JudgeCallError, PaidProviderBlocked, QuotaExhaustedError
from arbiter.judges.keys import key_problem
from arbiter.judges.ratelimit import RateLimiter
from arbiter.types import ModelResponse

API_KEY_ENV = "GROQ_API_KEY"
BASE_URL = "https://api.groq.com"

# Free plan limits per model (requests/day, tokens/minute, tokens/day), from
# Groq's rate-limit docs and independent write-ups, checked 2026-10-26.
FREE_PLAN_LIMITS: dict[str, dict[str, int]] = {
    "openai/gpt-oss-120b": {"rpd": 1_000, "tpm": 8_000, "tpd": 200_000},
    "openai/gpt-oss-20b": {"rpd": 1_000, "tpm": 8_000, "tpd": 200_000},
}
# Headers this far above the free values mean the account is on a paid plan.
PAID_TRIPWIRE_FACTOR = 4

CHARS_PER_TOKEN_LOWER_BOUND = 3.5  # conservative estimate for the pre-send size check
_BLOCKED_FINISH = {"content_filter"}


def _is_daily(message: str) -> bool:
    m = message.lower()
    return "per day" in m or "(rpd)" in m or "(tpd)" in m


class GroqClient:
    provider = "groq"
    billing = "free"

    def __init__(
        self,
        model: str = "openai/gpt-oss-120b",
        max_tokens: int = 2500,
        reasoning_effort: str | None = "low",
        seed: int = 0,
        requests_per_minute: float = 4,
        max_retries: int = 5,
        timeout_s: float = 120.0,
        http_client=None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        if model not in FREE_PLAN_LIMITS:
            raise ValueError(
                f"{model!r} is not on Arbiter's Groq free-plan list ({sorted(FREE_PLAN_LIMITS)}). "
                "Check console.groq.com/docs/rate-limits and /docs/models before adding it."
            )
        limits = FREE_PLAN_LIMITS[model]
        if max_tokens >= limits["tpm"]:
            raise ValueError(f"max_tokens must be below the free {limits['tpm']} tokens/minute limit")
        self.model = model
        self.max_tokens = max_tokens
        self.reasoning_effort = reasoning_effort
        self.seed = seed
        self.max_retries = max_retries
        self.timeout_s = timeout_s
        self.limits = limits
        self.limiter = RateLimiter(requests_per_minute, sleep=sleep)
        self._sleep = sleep
        self._http_client = http_client  # tests inject an httpx.MockTransport client
        self._sdk = None
        self._paid_detected: str | None = None
        self._lock = threading.Lock()

    def identity(self) -> dict:
        return {
            "provider": self.provider,
            "model": self.model,
            "max_tokens": self.max_tokens,
            "reasoning_effort": self.reasoning_effort,
            "temperature": 0.0,
            "seed": self.seed,
        }

    def preflight(self) -> None:
        """Called before a run is created: fail early if there's no key."""
        if self._http_client is None:
            problem = key_problem(API_KEY_ENV, os.environ.get(API_KEY_ENV))
            if problem:
                raise JudgeCallError(f"Groq key problem: {problem} (see .env.example)")

    def _client(self):
        with self._lock:
            if self._sdk is None:
                key = os.environ.get(API_KEY_ENV, "").strip() or ("test-key" if self._http_client else "")
                if not key:
                    raise JudgeCallError(f"no Groq key: add {API_KEY_ENV}=... to .env (see .env.example)")
                import groq

                self._sdk = groq.Groq(
                    api_key=key,
                    base_url=BASE_URL,  # never follow GROQ_BASE_URL
                    max_retries=0,  # we handle retries, so daily-quota 429s are seen
                    timeout=self.timeout_s,
                    http_client=self._http_client,
                )
            return self._sdk

    def _check_plan(self, headers) -> None:
        """Paid-plan tripwire, run on every response's rate-limit headers."""
        def num(name: str) -> int | None:
            try:
                return int(float(headers.get(name)))
            except (TypeError, ValueError):
                return None

        rpd, tpm = num("x-ratelimit-limit-requests"), num("x-ratelimit-limit-tokens")
        too_high = []
        if rpd is not None and rpd > PAID_TRIPWIRE_FACTOR * self.limits["rpd"]:
            too_high.append(f"{rpd:,} requests/day (free plan: {self.limits['rpd']:,})")
        if tpm is not None and tpm > PAID_TRIPWIRE_FACTOR * self.limits["tpm"]:
            too_high.append(f"{tpm:,} tokens/minute (free plan: {self.limits['tpm']:,})")
        if too_high:
            self._paid_detected = (
                f"this Groq key's account has {' and '.join(too_high)}, so it looks upgraded to a paid plan. "
                "Arbiter is free-only and stopped. Use a key from a Free-plan account."
            )
            raise PaidProviderBlocked(self._paid_detected)

    def complete(self, system: str, messages: list[dict], key_extra: dict | None = None) -> ModelResponse:
        import groq

        if self._paid_detected:
            raise PaidProviderBlocked(self._paid_detected)
        chars = len(system) + sum(len(m["content"]) for m in messages)
        if chars / CHARS_PER_TOKEN_LOWER_BOUND + self.max_tokens > self.limits["tpm"]:
            raise JudgeCallError(
                f"request (~{int(chars / CHARS_PER_TOKEN_LOWER_BOUND)} prompt tokens + {self.max_tokens} output) "
                f"is larger than the free plan's {self.limits['tpm']} tokens/minute; Groq would reject it"
            )

        params = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, *messages],
            "max_completion_tokens": self.max_tokens,
            "temperature": 0.0,
            "seed": self.seed,
            "include_reasoning": False,
        }
        if self.reasoning_effort:
            params["reasoning_effort"] = self.reasoning_effort

        last = "no attempt made"
        for attempt in range(self.max_retries + 1):
            self.limiter.wait()
            t0 = time.perf_counter()
            try:
                raw = self._client().chat.completions.with_raw_response.create(**params)
            except groq.RateLimitError as e:
                self._check_plan(e.response.headers)
                msg = str(e)
                if _is_daily(msg):
                    wait = re.search(r"try again in ([0-9hms.]+)", msg)
                    raise QuotaExhaustedError(
                        f"Groq free daily limit for {self.model} reached. Nothing was charged. "
                        f"Resume with --resume{' in about ' + wait.group(1) if wait else ' later'}."
                    ) from e
                last = "rate limited (per minute)"
                retry_after = e.response.headers.get("retry-after")
                self._sleep(float(retry_after) if retry_after else min(60.0, 5.0 * 2**attempt))
                continue
            except groq.AuthenticationError as e:
                raise JudgeCallError(f"Groq rejected the key in {API_KEY_ENV}: {e.message}") from e
            except groq.APIStatusError as e:
                if e.status_code == 413:
                    raise JudgeCallError(f"request too large for the free plan's tokens/minute limit: {e.message}") from e
                if e.status_code >= 500:
                    last = f"HTTP {e.status_code}"
                    self._sleep(min(60.0, 2.0 * 2**attempt))
                    continue
                raise JudgeCallError(f"Groq API error {e.status_code}: {e.message}") from e
            except (groq.APIConnectionError, groq.APITimeoutError) as e:
                last = f"connection error: {e}"
                self._sleep(min(60.0, 2.0 * 2**attempt))
                continue

            self._check_plan(raw.headers)  # before the reply is used or cached
            return self._to_response(raw.parse(), time.perf_counter() - t0)
        raise JudgeCallError(f"Groq call failed after {self.max_retries + 1} attempts ({last})")

    def _to_response(self, resp, latency: float) -> ModelResponse:
        choice = resp.choices[0] if resp.choices else None
        finish = getattr(choice, "finish_reason", None)
        text = (choice.message.content or "") if choice is not None else ""
        if finish in _BLOCKED_FINISH:
            stop = "refusal"
        elif finish == "length":
            stop = "max_tokens"
        else:
            stop = "end_turn"
        u = resp.usage
        return ModelResponse(
            text=text,
            input_tokens=(u.prompt_tokens or 0) if u else 0,
            output_tokens=(u.completion_tokens or 0) if u else 0,  # includes reasoning tokens
            cost_usd=0.0,  # free plan
            latency_s=latency,
            stop_reason=stop,
            model=getattr(resp, "model", None) or self.model,
        )
