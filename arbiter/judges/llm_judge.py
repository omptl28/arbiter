"""LLM judges: template + model client + strict parser + repair retries.

PairwiseLLMJudge   one pairwise case -> verdict A / B / tie, confidence, rationale
ScoreLLMJudge      one answer -> a score per criterion and a rationale (pointwise
                   and reference-based modes)

Both share the same loop: call the model, parse strictly, and on a parse error
show the model its own reply and the reason, then ask again.
"""

from __future__ import annotations

from typing import Callable

from arbiter.judges.base import JudgeCallError, ModelClient, QuotaExhaustedError
from arbiter.parsing import ParseError, parse_pairwise, parse_scores
from arbiter.templates import SCORE_MODES, PromptTemplate
from arbiter.types import PairwiseCase, ScoreCase, Verdict


def _judge_with_repairs(client: ModelClient, template: PromptTemplate, max_parse_retries: int, case_id: str,
                        system: str, messages: list[dict], parse: Callable[[str], object]) -> tuple[Verdict, object]:
    key_extra = {"template": template.ref, "template_hash": template.content_hash}
    v = Verdict(case_id=case_id)
    parsed = None
    all_cached = True
    for attempt in range(1 + max_parse_retries):
        try:
            resp = client.complete(system, messages, key_extra)
        except QuotaExhaustedError:
            raise  # the orchestrator stops the whole run; this case stays unjudged
        except JudgeCallError as e:
            v.status, v.error = "error", str(e)
            break

        v.attempts += 1
        v.input_tokens += resp.input_tokens
        v.output_tokens += resp.output_tokens
        v.cost_usd += resp.cost_usd or 0.0
        if not resp.cached:
            v.marginal_cost_usd += resp.cost_usd or 0.0
            v.latency_s += resp.latency_s
        all_cached = all_cached and resp.cached
        if resp.cache_key:
            v.cache_keys.append(resp.cache_key)
        v.raw_response = resp.text

        if resp.stop_reason == "refusal":
            v.status, v.error = "refused", "model declined to answer"
            break
        try:
            parsed = parse(resp.text)
        except ParseError as e:
            v.status, v.error = "parse_failed", str(e)
            # Show the model its own reply and what was wrong, then ask again.
            # The messages change, so the retry gets its own cache key.
            messages = messages + [
                {"role": "assistant", "content": resp.text or "(empty reply)"},
                {"role": "user", "content": template.render_repair(str(e))},
            ]
            continue
        v.status, v.error = "ok", None
        break

    v.cached = all_cached and v.attempts > 0
    return v, (parsed if v.status == "ok" else None)


class _LLMJudgeBase:
    modes: tuple[str, ...] = ()

    def __init__(self, client: ModelClient, template: PromptTemplate, max_parse_retries: int = 2):
        if template.mode not in self.modes:
            raise ValueError(f"template {template.ref} is for mode {template.mode!r}, not {' or '.join(self.modes)}")
        self.client = client
        self.template = template
        self.max_parse_retries = max_parse_retries
        self.name = f"{client.provider}:{client.model}"

    def describe(self) -> dict:
        return {
            "kind": "llm",
            "client": self.client.identity(),
            "template": self.template.ref,
            "template_hash": self.template.content_hash,
            "max_parse_retries": self.max_parse_retries,
        }


class PairwiseLLMJudge(_LLMJudgeBase):
    modes = ("pairwise",)

    def judge(self, case: PairwiseCase) -> Verdict:
        system, messages = self.template.render_pairwise(case)
        v, parsed = _judge_with_repairs(self.client, self.template, self.max_parse_retries, case.case_id,
                                        system, messages, parse_pairwise)
        if parsed is not None:
            v.verdict, v.confidence, v.rationale = parsed.verdict, parsed.confidence, parsed.rationale
        return v


class ScoreLLMJudge(_LLMJudgeBase):
    modes = SCORE_MODES

    def judge(self, case: ScoreCase) -> Verdict:
        t = self.template
        if t.mode == "reference" and not case.reference:
            return Verdict(case_id=case.case_id, status="error", error="reference template, but the case has no reference")
        system, messages = t.render_score(case)
        v, parsed = _judge_with_repairs(self.client, t, self.max_parse_retries, case.case_id, system, messages,
                                        lambda text: parse_scores(text, t.criteria, t.scale_min, t.scale_max))
        if parsed is not None:
            v.scores, v.rationale = parsed.scores, parsed.rationale
        return v
