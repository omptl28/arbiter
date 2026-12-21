"""Google Gemini adapter, free tier only (official `google-genai` SDK).

How this stays free:
- The key is read from GEMINI_API_KEY only, and passed to the SDK explicitly.
  The SDK on its own would prefer GOOGLE_API_KEY if both are set, which could
  be a key from a billed Google Cloud project. We never read GOOGLE_API_KEY.
- The client is pinned to the Gemini Developer API (AI Studio) with
  `enterprise=False, vertexai=False`. Vertex AI is always billed, and the SDK
  would otherwise switch to it if GOOGLE_GENAI_USE_VERTEXAI is set.
- Only models on Google's free-tier list are allowed (FREE_TIER_MODELS).
- Google only charges a project after you link a billing account and prepay.
  With no billing account, going over a limit returns HTTP 429 and nothing is
  charged. The one rule for you: never click "Set up billing" in AI Studio.
- On a daily-quota 429 we raise QuotaExhaustedError, so the run stops and can
  be resumed after the quota resets (midnight Pacific time).

Every call is recorded with cost $0.00.

Free-tier caveat: Google may use free-tier prompts to improve its products.
MT-Bench is public data, so that's fine here; don't send private data.
"""

from __future__ import annotations

import os
import re
import time
from typing import Callable

from arbiter.judges.base import JudgeCallError, QuotaExhaustedError
from arbiter.judges.keys import key_problem
from arbiter.judges.ratelimit import RateLimiter
from arbiter.types import ModelResponse

API_KEY_ENV = "GEMINI_API_KEY"

# Text models with a "Free of charge" free tier on ai.google.dev/gemini-api/docs/pricing
# (checked 2026-10-26; page last updated 2026-10-22).
FREE_TIER_MODELS = frozenset({
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.5-pro",
})

# Finish reasons that mean the output was blocked rather than answered.
_BLOCKED = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION", "IMAGE_SAFETY"}
_RETRY_DELAY = re.compile(r"retryDelay['\"]?\s*[:=]\s*['\"]?(\d+(?:\.\d+)?)s")


def _is_daily_quota(text: str) -> bool:
    """Per-minute 429s are worth waiting out; per-day ones are not.
    "limit: 0" means this model has no free quota for the project at all."""
    return "PerDay" in text or "per day" in text.lower() or "limit: 0" in text


def _retry_delay(text: str) -> float | None:
    m = _RETRY_DELAY.search(text)
    return float(m.group(1)) if m else None


class GeminiClient:
    provider = "gemini"
    billing = "free"

    def __init__(
        self,
        model: str = "gemini-3.8-flash",
        max_tokens: int = 8192,
        thinking_level: str | None = "medium",
        requests_per_minute: float = 8,
        max_retries: int = 5,
        timeout_s: float = 180.0,
        sdk_client=None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        if model not in FREE_TIER_MODELS:
            raise ValueError(
                f"{model!r} is not on Arbiter's Gemini free-tier list ({sorted(FREE_TIER_MODELS)}). "
                "Check ai.google.dev/gemini-api/docs/pricing before adding it."
            )
        self.model = model
        self.max_tokens = max_tokens
        self.thinking_level = thinking_level
        self.max_retries = max_retries
        self.timeout_s = timeout_s
        self.limiter = RateLimiter(requests_per_minute, sleep=sleep)
        self._sleep = sleep
        self._sdk = sdk_client

    def identity(self) -> dict:
        return {
            "provider": self.provider,
            "model": self.model,
            "max_tokens": self.max_tokens,
            "thinking_level": self.thinking_level,
        }

    def preflight(self) -> None:
        """Called before a run is created: fail early if there's no key."""
        if self._sdk is None:
            problem = key_problem(API_KEY_ENV, os.environ.get(API_KEY_ENV))
            if problem:
                raise JudgeCallError(f"Gemini key problem: {problem} (see .env.example)")

    def _client(self):
        if self._sdk is None:
            key = os.environ.get(API_KEY_ENV, "").strip()
            if not key:
                raise JudgeCallError(f"no Gemini key: add {API_KEY_ENV}=... to .env (see .env.example)")
            from google import genai
            from google.genai import types

            self._sdk = genai.Client(
                api_key=key,
                enterprise=False,  # Gemini Developer API (AI Studio), never Vertex AI
                vertexai=False,
                http_options=types.HttpOptions(
                    timeout=int(self.timeout_s * 1000),  # milliseconds
                    retry_options=types.HttpRetryOptions(attempts=1),  # we handle retries
                ),
            )
        return self._sdk

    def _request(self, system: str, messages: list[dict]):
        from google.genai import types

        contents = [
            types.Content(role="model" if m["role"] == "assistant" else "user", parts=[types.Part(text=m["content"])])
            for m in messages
        ]
        config = types.GenerateContentConfig(
            system_instruction=system,
            max_output_tokens=self.max_tokens,
            thinking_config=types.ThinkingConfig(thinking_level=self.thinking_level) if self.thinking_level else None,
        )
        return self._client().models.generate_content(model=self.model, contents=contents, config=config)

    def complete(self, system: str, messages: list[dict], key_extra: dict | None = None) -> ModelResponse:
        import httpx
        from google.genai import errors

        last = "no attempt made"
        for attempt in range(self.max_retries + 1):
            self.limiter.wait()
            t0 = time.perf_counter()
            try:
                resp = self._request(system, messages)
            except errors.APIError as e:
                text = f"{e.message} {e.details}"
                last = f"HTTP {e.code}: {e.message}"
                if e.code == 429:
                    if _is_daily_quota(text):
                        raise QuotaExhaustedError(
                            f"Gemini free-tier quota for {self.model} is used up ({e.message}). Nothing was charged. "
                            "Resume after midnight Pacific time, or switch to another free model."
                        ) from e
                    self._sleep(_retry_delay(text) or min(60.0, 5.0 * 2**attempt))
                    continue
                if e.code in (500, 502, 503, 504):
                    self._sleep(min(60.0, 2.0 * 2**attempt))
                    continue
                if e.code in (401, 403) or "API key" in str(e.message):
                    raise JudgeCallError(f"Gemini rejected the key in {API_KEY_ENV}: {e.message}") from e
                raise JudgeCallError(f"Gemini API error {e.code}: {e.message}") from e
            except httpx.TransportError as e:
                last = f"connection error: {e}"
                self._sleep(min(60.0, 2.0 * 2**attempt))
                continue
            return self._to_response(resp, time.perf_counter() - t0)
        raise JudgeCallError(f"Gemini call failed after {self.max_retries + 1} attempts ({last})")

    def _to_response(self, resp, latency: float) -> ModelResponse:
        cand = (resp.candidates or [None])[0]
        finish = getattr(getattr(cand, "finish_reason", None), "name", None) or str(getattr(cand, "finish_reason", "") or "")
        blocked = bool(resp.prompt_feedback and getattr(resp.prompt_feedback, "block_reason", None))
        parts = (cand.content.parts or []) if cand is not None and cand.content is not None else []
        text = "".join(p.text for p in parts if getattr(p, "text", None) and not getattr(p, "thought", False))

        if blocked or finish in _BLOCKED:
            stop = "refusal"
        elif finish == "MAX_TOKENS":
            stop = "max_tokens"
        else:
            stop = "end_turn"

        u = resp.usage_metadata
        input_tokens = (getattr(u, "prompt_token_count", 0) or 0) if u else 0
        output_tokens = ((getattr(u, "candidates_token_count", 0) or 0) + (getattr(u, "thoughts_token_count", 0) or 0)) if u else 0
        return ModelResponse(
            text=text,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=0.0,  # free tier
            latency_s=latency,
            stop_reason=stop,
            model=getattr(resp, "model_version", None) or self.model,
        )
