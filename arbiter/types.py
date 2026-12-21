"""Core data types shared across the package.

Plain dataclasses keep these easy to serialize to JSON and SQLite.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Literal

# A pairwise verdict is always expressed in *presentation* space: "A" is whichever
# response the judge was shown first. Human votes are converted to the same space
# when a case is built, so judge and human labels are directly comparable.
PairLabel = Literal["A", "B", "tie"]
PAIR_LABELS: tuple[str, ...] = ("A", "B", "tie")


@dataclass(frozen=True)
class Message:
    role: str  # "user" or "assistant"
    content: str


@dataclass(frozen=True)
class HumanVote:
    annotator: str  # e.g. "expert_24" or "author_2"
    label: PairLabel  # in presentation space


@dataclass(frozen=True)
class PairwiseCase:
    """One prompt plus two candidate responses, with the human votes on it."""

    case_id: str
    question_id: int
    turn: int  # 1 = judge the first answer, 2 = judge the follow-up answer
    category: str
    model_a: str  # model shown first to the judge
    model_b: str  # model shown second
    conversation_a: tuple[Message, ...]
    conversation_b: tuple[Message, ...]
    human_votes: tuple[HumanVote, ...]
    split: str = "test"  # "dev" (prompt tuning) or "test" (reported numbers)

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "PairwiseCase":
        return PairwiseCase(
            case_id=d["case_id"],
            question_id=int(d["question_id"]),
            turn=int(d["turn"]),
            category=d["category"],
            model_a=d["model_a"],
            model_b=d["model_b"],
            conversation_a=tuple(Message(**m) for m in d["conversation_a"]),
            conversation_b=tuple(Message(**m) for m in d["conversation_b"]),
            human_votes=tuple(HumanVote(**v) for v in d["human_votes"]),
            split=d.get("split", "test"),
        )

    def answer(self, side: str) -> str:
        """The assistant message being judged (the `turn`-th assistant reply)."""
        conv = self.conversation_a if side == "A" else self.conversation_b
        replies = [m.content for m in conv if m.role == "assistant"]
        return replies[self.turn - 1]


@dataclass(frozen=True)
class ScoreCase:
    """One answer to be scored on its own (pointwise and reference-based modes).

    `conversation` ends with the judged answer; earlier messages are context.
    """

    case_id: str
    group_id: int  # the unit the bootstrap resamples: MT-Bench question, HelpSteer2 prompt
    dataset: str
    category: str
    turn: int  # which assistant reply in `conversation` is judged (the last one)
    conversation: tuple[Message, ...]
    model: str = ""  # MT-Bench: the model that wrote the answer
    reference: tuple[str, ...] = ()  # gold answers, one per turn (reference mode)
    reference_source: str = ""  # "human" or "gpt-4"
    human_scores: tuple[tuple[str, float], ...] = ()  # HelpSteer2: (criterion, rating) pairs
    split: str = "test"

    def answer(self) -> str:
        return [m.content for m in self.conversation if m.role == "assistant"][self.turn - 1]

    def question(self) -> str:
        """The user message the judged answer replies to."""
        return [m.content for m in self.conversation if m.role == "user"][self.turn - 1]

    @property
    def human(self) -> dict[str, float]:
        return dict(self.human_scores)


@dataclass
class ModelResponse:
    """What a model adapter returns for one call."""

    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float | None = 0.0
    latency_s: float = 0.0
    stop_reason: str | None = None
    model: str = ""
    cached: bool = False  # True when served from the judge-call cache
    cache_key: str = ""


@dataclass
class Verdict:
    """The judge's decision on one case, plus everything needed to audit it."""

    case_id: str
    variant: str = "base"  # bias-probe variant ("base", later "swapped", "padded", ...)
    status: str = "ok"  # ok | parse_failed | refused | error
    verdict: str | None = None  # "A" | "B" | "tie" when status == "ok"
    confidence: float | None = None
    rationale: str | None = None
    attempts: int = 0
    cached: bool = False  # every attempt was served from cache
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0  # what the underlying calls cost when first made
    marginal_cost_usd: float = 0.0  # what this run actually spent (0 on cache hits)
    latency_s: float = 0.0
    cache_keys: list[str] = field(default_factory=list)
    error: str | None = None
    raw_response: str | None = None
    scores: dict[str, float] | None = None  # score modes: one number per criterion
