"""Strict parser for judge replies.

The parser never guesses. A reply either matches the expected schema exactly
or raises ParseError with a reason, which the judge sends back to the model in
a repair message. A reply that still fails after the retries is recorded as a
parse failure, never scored as a verdict.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)
_VERDICTS = {"a": "A", "b": "B", "tie": "tie"}


class ParseError(ValueError):
    pass


@dataclass(frozen=True)
class ParsedPairwise:
    verdict: str  # "A" | "B" | "tie"
    confidence: float
    rationale: str


def _extract_json_object(text: str) -> dict:
    s = text.strip()
    m = _FENCE.match(s)
    if m:  # tolerate a ```json fence around the object
        s = m.group(1).strip()
    if not s.startswith("{"):
        raise ParseError("the reply must be a single JSON object and start with '{'")
    try:
        obj = json.loads(s)
    except json.JSONDecodeError as e:
        raise ParseError(f"the reply is not valid JSON ({e.msg} at position {e.pos})") from e
    if not isinstance(obj, dict):
        raise ParseError("the reply must be a JSON object")
    return obj


def parse_pairwise(text: str) -> ParsedPairwise:
    obj = _extract_json_object(text)

    missing = {"rationale", "verdict", "confidence"} - obj.keys()
    if missing:
        raise ParseError(f"missing required field(s): {', '.join(sorted(missing))}")

    raw_verdict = obj["verdict"]
    if not isinstance(raw_verdict, str) or raw_verdict.strip().lower() not in _VERDICTS:
        raise ParseError(f'"verdict" must be "A", "B" or "tie", got {raw_verdict!r}')

    conf = obj["confidence"]
    if isinstance(conf, bool) or not isinstance(conf, (int, float)):
        raise ParseError(f'"confidence" must be a number, got {conf!r}')
    if not 0.0 <= float(conf) <= 1.0:
        raise ParseError(f'"confidence" must be between 0 and 1, got {conf}')

    rationale = obj["rationale"]
    if not isinstance(rationale, str) or not rationale.strip():
        raise ParseError('"rationale" must be a non-empty string')

    return ParsedPairwise(
        verdict=_VERDICTS[raw_verdict.strip().lower()],
        confidence=float(conf),
        rationale=rationale.strip(),
    )


@dataclass(frozen=True)
class ParsedScores:
    scores: dict[str, float]
    rationale: str


def parse_scores(text: str, criteria: tuple[str, ...], lo: int, hi: int) -> ParsedScores:
    """Score modes: {"rationale": str, "scores": {criterion: whole number in [lo, hi]}}.

    Every criterion must be present and no others; a score must be a whole
    number (7 or 7.0, not 7.5 or "7").
    """
    obj = _extract_json_object(text)
    missing = {"rationale", "scores"} - obj.keys()
    if missing:
        raise ParseError(f"missing required field(s): {', '.join(sorted(missing))}")
    scores = obj["scores"]
    if not isinstance(scores, dict):
        raise ParseError('"scores" must be an object with one number per criterion')
    absent = [c for c in criteria if c not in scores]
    extra = sorted(set(scores) - set(criteria))
    if absent or extra:
        parts = ([f"missing {', '.join(absent)}"] if absent else []) + ([f"unexpected {', '.join(extra)}"] if extra else [])
        raise ParseError(f'"scores" must have exactly these keys: {", ".join(criteria)} ({"; ".join(parts)})')
    out = {}
    for c in criteria:
        v = scores[c]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or float(v) != int(v):
            raise ParseError(f'score for "{c}" must be a whole number from {lo} to {hi}, got {v!r}')
        if not lo <= int(v) <= hi:
            raise ParseError(f'score for "{c}" must be from {lo} to {hi}, got {v}')
        out[c] = float(int(v))
    rationale = obj["rationale"]
    if not isinstance(rationale, str) or not rationale.strip():
        raise ParseError('"rationale" must be a non-empty string')
    return ParsedScores(scores=out, rationale=rationale.strip())
