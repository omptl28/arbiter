"""List prices, used to put the free judges on one cost-quality chart (Week 5)."""

from __future__ import annotations

# List-price equivalents for the FREE judges.
#
# Arbiter only runs these models on free tiers, so nothing is ever charged and
# every recorded cost stays $0. To put the judges on one cost-quality chart, we
# also report what the same tokens would cost at each provider's published paid
# rate. This table is never used to decide whether a call is allowed: the
# free-only lock lives in each client's `billing` attribute.
#
# judge name -> (input $/MTok, output $/MTok incl. reasoning/thinking, source, as of)
LIST_PRICE_AS_OF = "2026-10-29"
LIST_PRICES: dict[str, tuple[float, float, str]] = {
    "gemini:gemini-3.5-flash-lite": (0.30, 2.50, "ai.google.dev/gemini-api/docs/pricing (Standard paid tier; page updated 2026-10-28)"),
    "groq:openai/gpt-oss-120b": (0.15, 0.60, "Groq on-demand rate as listed by third-party trackers (e.g. morphllm.com/groq-pricing, 2026-10); groq.com/pricing did not render the 120B row"),
}
LOCAL_PREFIXES = ("ollama:",)  # runs on this machine: $0 per token; time is reported instead


def list_price_usd(judge_name: str, input_tokens: int, output_tokens: int) -> float | None:
    """What these tokens would cost at the paid list price; 0 for local judges; None if unknown."""
    if judge_name.startswith(LOCAL_PREFIXES) or judge_name.startswith("baseline:"):
        return 0.0
    if judge_name not in LIST_PRICES:
        return None
    p_in, p_out, _ = LIST_PRICES[judge_name]
    return (input_tokens * p_in + output_tokens * p_out) / 1_000_000
