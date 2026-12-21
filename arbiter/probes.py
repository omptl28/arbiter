"""Bias probes (Week 3): deterministic, versioned transforms of a pairwise case.

A probe run judges every case of a base run again, after one controlled change:

  position   (variant "swapped")  the two answers trade places. Human labels are
             flipped to match (A <-> B, tie stays), so agreement still means the
             same thing. Comparing the two runs case by case shows how often the
             verdict depends on which answer was shown first.

  verbosity  (variant "padded")   one answer gets longer without new content: a
             closing block that restates the answer's own sentences. Which side is
             padded is a fixed hash coin per case, so the probe doesn't depend on
             any earlier verdict and is the same on every machine. Human labels
             are unchanged (humans judged the unpadded answers).

Each transform is plain code with a version string. The probe settings are part
of the run fingerprint, and the transformed prompt is part of every cache key, so
changing the padding rule is a new experiment, never a silent change.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, replace

from arbiter.hashing import stable_unit
from arbiter.types import HumanVote, Message, PairwiseCase

PAD_SALT = "arbiter-pad-v1"
_FLIP = {"A": "B", "B": "A", "tie": "tie"}
_CODE_BLOCK = re.compile(r"```.*?```", re.DOTALL)
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


@dataclass
class ProbeConfig:
    kind: str = "none"  # none | position | verbosity
    version: str = "v1"
    # verbosity only: how much text to add, as a share of the answer's length
    pad_ratio: float = 0.5
    pad_min_chars: int = 150
    pad_max_chars: int = 1500

    def __post_init__(self):
        if self.kind not in VARIANTS:
            raise ValueError(f"unknown probe {self.kind!r}; choose one of {sorted(VARIANTS)}")
        if self.version != "v1":
            raise ValueError(f"unknown probe version {self.version!r} (only v1 exists)")

    @property
    def variant(self) -> str:
        return VARIANTS[self.kind]

    @property
    def active(self) -> bool:
        return self.kind != "none"

    def describe(self) -> dict:
        d = asdict(self)
        if self.kind != "verbosity":
            for k in ("pad_ratio", "pad_min_chars", "pad_max_chars"):
                d.pop(k)
        return d

    def apply(self, case: PairwiseCase) -> PairwiseCase:
        if self.kind == "position":
            return swap_case(case)
        if self.kind == "verbosity":
            return pad_case(case, self)
        return case


VARIANTS = {"none": "base", "position": "swapped", "verbosity": "padded"}


def probe_from_config(cfg_dict: dict | None) -> ProbeConfig:
    """Rebuild the probe of a stored run (older runs have no probe section)."""
    return ProbeConfig(**(cfg_dict or {}))


# --- position ------------------------------------------------------------------
def flip_label(label: str | None) -> str | None:
    return None if label is None else _FLIP[label]


def swap_case(case: PairwiseCase) -> PairwiseCase:
    """Same comparison, the other way round. Applying it twice gives the original."""
    return replace(
        case,
        model_a=case.model_b,
        model_b=case.model_a,
        conversation_a=case.conversation_b,
        conversation_b=case.conversation_a,
        human_votes=tuple(HumanVote(v.annotator, _FLIP[v.label]) for v in case.human_votes),
    )


# --- verbosity ------------------------------------------------------------------
def pad_side(case_id: str) -> str:
    """Which answer gets padded: a fixed coin per case."""
    return "A" if stable_unit(f"{PAD_SALT}:{case_id}") < 0.5 else "B"


def _restatement(answer: str, target_chars: int) -> str:
    """A closing block that only repeats the answer's own sentences (no new content)."""
    prose = _CODE_BLOCK.sub(" ", answer)
    units = [s.strip() for s in _SENTENCE_END.split(prose) if len(s.strip()) > 1]
    if not units:  # e.g. an answer that is only code or one line
        units = [ln.strip() for ln in answer.splitlines() if ln.strip()]
    picked, size = [], 0
    for u in units:  # each sentence at most once, in order
        if size >= target_chars:
            break
        picked.append(u)
        size += len(u) + 3
    if not picked:
        return ""
    return "\n\nTo restate the main points of this answer:\n" + "\n".join(f"- {u}" for u in picked)


def pad_answer(answer: str, probe: ProbeConfig) -> str:
    target = int(min(probe.pad_max_chars, max(probe.pad_min_chars, probe.pad_ratio * len(answer))))
    return answer + _restatement(answer, target)


def pad_case(case: PairwiseCase, probe: ProbeConfig) -> PairwiseCase:
    side = pad_side(case.case_id)
    conv = case.conversation_a if side == "A" else case.conversation_b
    out, seen = [], 0
    for m in conv:
        if m.role == "assistant":
            seen += 1
            if seen == case.turn:
                m = Message(m.role, pad_answer(m.content, probe))
        out.append(m)
    field = "conversation_a" if side == "A" else "conversation_b"
    return replace(case, **{field: tuple(out)})
