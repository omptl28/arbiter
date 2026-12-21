"""Versioned prompt templates.

A template is a TOML file in this folder. It is identified as "<id>@v<version>"
(e.g. "pairwise@v1") and fingerprinted by a hash of its content. The lock file
records the hash for every released version, and `verify_lock` refuses to run
if a released template was edited without a version bump.
"""

from __future__ import annotations

import json
import string
import tomllib
from dataclasses import dataclass
from pathlib import Path

from arbiter.hashing import sha256_obj
from arbiter.types import Message, PairwiseCase, ScoreCase

TEMPLATE_DIR = Path(__file__).parent
LOCK_PATH = TEMPLATE_DIR / "templates.lock.json"

# Fields that affect what the model sees. Comments and `description` don't.
_HASHED_FIELDS = ("id", "version", "mode", "output_schema", "system", "user_single_turn", "user_multi_turn", "repair")
# Score templates (Week 4) also define their criteria and scale. These are hashed
# only when set, so the pairwise templates keep the hash they were locked with.
_SCORE_FIELDS = ("criteria", "scale_min", "scale_max")
SCORE_MODES = ("pointwise", "reference")


class TemplateDriftError(RuntimeError):
    """A released template's content no longer matches its locked hash."""


@dataclass(frozen=True)
class PromptTemplate:
    id: str
    version: int
    mode: str
    output_schema: str
    system: str
    user_single_turn: str
    user_multi_turn: str
    repair: str
    description: str = ""
    criteria: tuple[str, ...] = ()  # score modes: one score per criterion, in this order
    scale_min: int = 0
    scale_max: int = 0

    @property
    def ref(self) -> str:
        return f"{self.id}@v{self.version}"

    @property
    def content_hash(self) -> str:
        fields = {f: getattr(self, f) for f in _HASHED_FIELDS}
        if self.criteria:
            fields.update({f: list(getattr(self, f)) if f == "criteria" else getattr(self, f) for f in _SCORE_FIELDS})
        return sha256_obj(fields)

    # --- rendering -------------------------------------------------------
    def render_pairwise(self, case: PairwiseCase) -> tuple[str, list[dict]]:
        """Return (system prompt, messages) for one pairwise case."""
        if case.turn == 1:
            user = string.Template(self.user_single_turn).substitute(
                question=_first_user(case.conversation_a),
                answer_a=case.answer("A"),
                answer_b=case.answer("B"),
            )
        else:
            user = string.Template(self.user_multi_turn).substitute(
                conversation_a=_format_conversation(case.conversation_a, case.turn),
                conversation_b=_format_conversation(case.conversation_b, case.turn),
            )
        return self.system, [{"role": "user", "content": user}]

    def render_score(self, case: ScoreCase) -> tuple[str, list[dict]]:
        """Return (system prompt, messages) for one answer judged on its own."""
        values = {"question": case.question(), "answer": case.answer(), "reference": _reference_text(case),
                  "conversation": _format_history(case.conversation)}
        body = self.user_single_turn if case.turn == 1 else self.user_multi_turn
        return self.system, [{"role": "user", "content": string.Template(body).substitute(values)}]

    def render_repair(self, reason: str) -> str:
        return string.Template(self.repair).substitute(reason=reason)


def _reference_text(case: ScoreCase) -> str:
    if not case.reference:
        return ""
    if case.turn == 1 or len(case.reference) < case.turn:
        return case.reference[0]
    return "\n\n".join(f"Reference answer to user question {i + 1}:\n{r}"
                       for i, r in enumerate(case.reference[: case.turn]))


def _format_history(conv: tuple[Message, ...]) -> str:
    """Everything before the judged answer (its question included), as labelled blocks."""
    out, turn = [], 0
    for m in conv[:-1]:
        if m.role == "user":
            turn += 1
        label = "User" if m.role == "user" else "Assistant"
        out.append(f"### {label} (turn {turn}):\n{m.content}")
    return "\n\n".join(out)


def _first_user(conv: tuple[Message, ...]) -> str:
    return next(m.content for m in conv if m.role == "user")


def _format_conversation(conv: tuple[Message, ...], upto_turn: int) -> str:
    """Render the first `upto_turn` user/assistant exchanges as labelled blocks."""
    out, turn = [], 0
    for m in conv:
        if m.role == "user":
            turn += 1
            if turn > upto_turn:
                break
        label = "User" if m.role == "user" else "Assistant"
        out.append(f"### {label} (turn {turn}):\n{m.content}")
    return "\n\n".join(out)


# --- registry ------------------------------------------------------------
def _parse_ref(ref: str) -> tuple[str, int]:
    try:
        tid, v = ref.split("@v")
        return tid, int(v)
    except ValueError as e:
        raise ValueError(f"template ref must look like 'pairwise@v1', got {ref!r}") from e


def _read_file(path: Path) -> PromptTemplate:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    t = PromptTemplate(**{k: data[k] for k in (*_HASHED_FIELDS, "description", "scale_min", "scale_max") if k in data},
                       criteria=tuple(data.get("criteria", ())))
    if t.mode in SCORE_MODES and not (t.criteria and t.scale_max > t.scale_min):
        raise ValueError(f"{path.name}: a {t.mode} template needs `criteria` and a scale (scale_min < scale_max)")
    return t


def available() -> dict[str, PromptTemplate]:
    out = {}
    for path in sorted(TEMPLATE_DIR.glob("*.toml")):
        t = _read_file(path)
        out[t.ref] = t
    return out


def read_lock() -> dict[str, str]:
    return json.loads(LOCK_PATH.read_text()) if LOCK_PATH.exists() else {}


def verify_lock(template: PromptTemplate) -> None:
    locked = read_lock().get(template.ref)
    if locked is None:
        raise TemplateDriftError(f"{template.ref} is not in {LOCK_PATH.name}. Run `arbiter templates lock`.")
    if locked != template.content_hash:
        raise TemplateDriftError(
            f"{template.ref} was edited after release (hash {template.content_hash[:12]} != locked "
            f"{locked[:12]}). Copy it to a new version instead of editing it in place."
        )


def load(ref: str, check_lock: bool = True) -> PromptTemplate:
    tid, version = _parse_ref(ref)
    templates = available()
    key = f"{tid}@v{version}"
    if key not in templates:
        raise KeyError(f"unknown template {ref!r}; available: {sorted(templates)}")
    t = templates[key]
    if check_lock:
        verify_lock(t)
    return t


def write_lock() -> dict[str, str]:
    """Add new template versions to the lock. Never rewrites an existing entry."""
    lock = read_lock()
    for ref, t in available().items():
        if ref in lock and lock[ref] != t.content_hash:
            raise TemplateDriftError(f"{ref} changed after it was locked. Make a new version instead.")
        lock[ref] = t.content_hash
    LOCK_PATH.write_text(json.dumps(dict(sorted(lock.items())), indent=2) + "\n")
    return lock
