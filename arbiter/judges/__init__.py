"""Judges and the model adapters behind them."""

from __future__ import annotations

from arbiter import templates
from arbiter.cache import CachedClient, JudgeCache
from arbiter.config import JudgeConfig
from arbiter.judges.base import Judge, JudgeCallError, ModelClient, PaidProviderBlocked, QuotaExhaustedError
from arbiter.judges.baselines import BaselineJudge
from arbiter.judges.llm_judge import PairwiseLLMJudge, ScoreLLMJudge

PROVIDERS = ("gemini", "groq", "ollama", "fake")


def build_client(cfg: JudgeConfig) -> ModelClient:
    if cfg.provider == "gemini":
        from arbiter.judges.gemini_client import GeminiClient

        return GeminiClient(model=cfg.model, max_tokens=cfg.max_tokens, thinking_level=cfg.thinking_level,
                            requests_per_minute=cfg.requests_per_minute)
    if cfg.provider == "groq":
        from arbiter.judges.groq_client import GroqClient

        return GroqClient(model=cfg.model, max_tokens=cfg.max_tokens, reasoning_effort=cfg.reasoning_effort,
                          seed=cfg.seed, requests_per_minute=cfg.requests_per_minute)
    if cfg.provider == "ollama":
        from arbiter.judges.ollama_client import OllamaClient

        return OllamaClient(model=cfg.model, base_url=cfg.base_url, num_ctx=cfg.num_ctx,
                            max_tokens=cfg.max_tokens, seed=cfg.seed, think=cfg.think)
    if cfg.provider == "fake":
        from arbiter.judges.fake import FakeClient

        return FakeClient(model=cfg.model)
    raise ValueError(f"unknown provider {cfg.provider!r} (supported: {', '.join(PROVIDERS)})")


def check_billing(client: ModelClient, allow_paid: bool) -> None:
    """The free-only lock: refuse a paid client unless the config opted in."""
    billing = getattr(client, "billing", "paid")  # unknown clients count as paid
    if billing != "free" and not allow_paid:
        raise PaidProviderBlocked(
            f"{client.provider}:{client.model} is a paid API and Arbiter is in free-only mode. "
            "Nothing was sent. To allow paid calls, set `allow_paid = true` under [runtime] in the config."
        )


def build_judge(cfg: JudgeConfig, cache: JudgeCache | None = None, client: ModelClient | None = None,
                allow_paid: bool = False, cache_only: bool = False) -> Judge:
    if cfg.kind == "baseline":
        return BaselineJudge(cfg.strategy, seed=cfg.seed)
    if cfg.kind == "llm":
        inner = client or build_client(cfg)
        check_billing(inner, allow_paid)
        preflight = getattr(inner, "preflight", None)
        if callable(preflight):
            preflight()  # e.g. Gemini: is the key there? Raises before any run is created.
        if cache_only and cache is None:
            raise ValueError("cache_only needs a cache")
        wrapped = CachedClient(inner, cache, cache_only=cache_only) if cache is not None else inner
        template = templates.load(cfg.template)
        cls = PairwiseLLMJudge if template.mode == "pairwise" else ScoreLLMJudge
        return cls(wrapped, template, max_parse_retries=cfg.max_parse_retries)
    raise ValueError(f"unknown judge kind {cfg.kind!r} (supported: llm, baseline)")


__all__ = [
    "BaselineJudge", "Judge", "JudgeCallError", "ModelClient", "PaidProviderBlocked", "PairwiseLLMJudge", "ScoreLLMJudge",
    "QuotaExhaustedError", "build_client", "build_judge", "check_billing",
]
