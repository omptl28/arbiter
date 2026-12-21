"""The two interfaces everything else is built on.

ModelClient: one LLM call. Text in, text out, plus token counts and cost.
    Every provider is an adapter that implements this: Groq and
    Gemini (free tiers) and Ollama (local, free). The cache wraps a
    ModelClient and is itself a ModelClient.

Judge: one case in, one Verdict out. An LLM judge is a ModelClient plus a
    prompt template plus a parser. Baseline judges (random, always-A,
    prefer-longer) implement Judge directly and make no model calls.

Every ModelClient declares `billing`: "free" or "paid". Arbiter refuses to
build a paid client unless the run config sets `allow_paid = true`.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from arbiter.types import ModelResponse, PairwiseCase, Verdict


class JudgeCallError(RuntimeError):
    """The provider call failed after retries (network, 5xx, auth...). Not cached;
    the case is retried on --resume."""


class CacheOnlyMiss(JudgeCallError):
    """A cache-only run (`--cache-only`) needed a call that isn't in the cache. Nothing was sent."""


class QuotaExhaustedError(JudgeCallError):
    """A free-tier daily quota is used up. The run stops cleanly (nothing is
    charged) and can be resumed after the quota resets."""


class PaidProviderBlocked(RuntimeError):
    """A config asked for a paid provider while free-only mode is on."""


@runtime_checkable
class ModelClient(Protocol):
    provider: str
    model: str
    billing: str  # "free" or "paid"

    def identity(self) -> dict:
        """Every setting that can change the model's output. Part of the cache key."""
        ...

    def complete(self, system: str, messages: list[dict], key_extra: dict | None = None) -> ModelResponse:
        """Run one call. `key_extra` is extra cache-key material (e.g. the template hash)."""
        ...


@runtime_checkable
class Judge(Protocol):
    name: str

    def describe(self) -> dict:
        """Settings that define this judge. Part of the run fingerprint."""
        ...

    def judge(self, case: PairwiseCase) -> Verdict: ...
