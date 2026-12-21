"""Baseline judges: no model calls, zero cost.

They answer "how good is a judge that knows nothing?" An LLM judge's agreement
with humans only means something next to these numbers.

- random:   uniform over A / B / tie (seeded by case id, so it is reproducible)
- always_a: always picks the first response (pure position bias)
- longer:   picks the longer answer (pure verbosity bias)

In the score modes (one answer at a time) a baseline returns a single number:
"longer" scores an answer by its length in characters, "random" by a seeded
coin. Only rank-based metrics are meaningful for them; always_a has no
score-mode version.
"""

from __future__ import annotations

from arbiter.hashing import stable_unit
from arbiter.types import PairwiseCase, ScoreCase, Verdict

STRATEGIES = ("random", "always_a", "longer")


class BaselineJudge:
    def __init__(self, strategy: str, seed: int = 0):
        if strategy not in STRATEGIES:
            raise ValueError(f"unknown baseline {strategy!r}; choose from {STRATEGIES}")
        self.strategy = strategy
        self.seed = seed
        self.name = f"baseline:{strategy}"

    def describe(self) -> dict:
        return {"kind": "baseline", "strategy": self.strategy, "seed": self.seed}

    def judge(self, case: PairwiseCase | ScoreCase) -> Verdict:
        if isinstance(case, ScoreCase):
            return self._score(case)
        if self.strategy == "random":
            u = stable_unit(f"random:{self.seed}:{case.case_id}")
            verdict = "A" if u < 1 / 3 else ("B" if u < 2 / 3 else "tie")
            rationale = "Random choice."
        elif self.strategy == "always_a":
            verdict, rationale = "A", "Always picks the first response."
        else:
            la, lb = len(case.answer("A")), len(case.answer("B"))
            verdict = "A" if la > lb else ("B" if lb > la else "tie")
            rationale = f"Picks the longer answer ({la} vs {lb} characters)."
        return Verdict(case_id=case.case_id, status="ok", verdict=verdict, rationale=rationale, attempts=0)

    def _score(self, case: ScoreCase) -> Verdict:
        if self.strategy == "always_a":
            raise ValueError("always_a has no score-mode version (there is no 'A' when one answer is judged)")
        if self.strategy == "random":
            scores, why = {"random": stable_unit(f"random:{self.seed}:{case.case_id}")}, "Random score."
        else:
            scores, why = {"length": float(len(case.answer()))}, "Scores the answer by its length in characters."
        return Verdict(case_id=case.case_id, status="ok", scores=scores, rationale=why, attempts=0)
