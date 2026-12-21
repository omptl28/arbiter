"""Score-mode datasets (Week 4): one answer per case, judged on its own.

mtbench_single     every MT-Bench answer in the split (one per question, turn and
                   model). There are no human scores; the per-answer scores are
                   turned into pairwise verdicts and checked against the expert
                   votes on the same pairs.
mtbench_reference  the math, reasoning and coding answers (questions 101-130),
                   with a gold answer per turn. The gold answer is the short
                   human-written one from MT-Bench's question file when there is
                   one, and GPT-4's reference answer otherwise (FastChat uses
                   GPT-4's for these categories; some of them are wrong, which
                   the human ones fix). The source is recorded per case.
helpsteer2         NVIDIA HelpSteer2 validation set: 519 prompts x 2 responses,
                   each rated 0-4 by people on helpfulness, correctness,
                   coherence, complexity and verbosity. Split dev/test by prompt.

Sources (downloaded 2026-10-27; hashes pinned):
  data/raw/fastchat_mtbench/question.jsonl         github.com/lm-sys/FastChat (Apache-2.0)
  data/raw/fastchat_mtbench/reference_gpt-4.jsonl  same repository
  data/raw/helpsteer2/validation.jsonl.gz          huggingface.co/datasets/nvidia/HelpSteer2 (CC-BY-4.0)
"""

from __future__ import annotations

import gzip
import json
import re
from pathlib import Path

from arbiter.data import mtbench
from arbiter.hashing import sha256_obj, sha256_file, stable_unit
from arbiter.types import Message, ScoreCase

RAW = Path("data/raw")
QUESTIONS_PATH = RAW / "fastchat_mtbench/question.jsonl"
GPT4_REFS_PATH = RAW / "fastchat_mtbench/reference_gpt-4.jsonl"
HELPSTEER2_PATH = RAW / "helpsteer2/validation.jsonl.gz"

PINNED = {
    QUESTIONS_PATH: "119565adbab82227089cefdb44c8d7e2cf04dc0a0ec233634c82e7d4e2a944f7",
    GPT4_REFS_PATH: "f957a5bc977badb66885ec970e6cd08527845780313f0995764260e5777b9b3f",
    HELPSTEER2_PATH: "610eeb5289494d613c4c0f70aade2df8df0b499f3a24e76d232f74e6909d010a",
}
REFERENCE_CATEGORIES = ("reasoning", "math", "coding")  # questions 101-130, as in FastChat
HELPSTEER2_CRITERIA = ("helpfulness", "correctness", "coherence", "complexity", "verbosity")
HS2_SPLIT_SALT = "arbiter-hs2-split-v1"
HS2_DEV_SHARE = 0.2
BUILDER_VERSION = "scoresets-v1"  # bump when the way cases are built changes


def _check_pinned(path: Path) -> None:
    if not path.exists():
        raise FileNotFoundError(f"{path} not found (see arbiter/data/scoresets.py for the source)")
    digest = sha256_file(path)
    if digest != PINNED[path]:
        print(f"WARNING: {path} checksum {digest[:12]} differs from the pinned {PINNED[path][:12]}.")


# --- MT-Bench single answers ---------------------------------------------------
def _answers(split: str) -> dict[tuple[int, int, str], tuple[Message, ...]]:
    """(question, turn, model) -> conversation up to and including that answer."""
    out: dict[tuple[int, int, str], tuple[Message, ...]] = {}
    for c in mtbench.load_cases(split=split):
        for model, conv in ((c.model_a, c.conversation_a), (c.model_b, c.conversation_b)):
            n_user = 0
            cut = []
            for m in conv:
                if m.role == "user":
                    n_user += 1
                    if n_user > c.turn:
                        break
                cut.append(m)
            out[(c.question_id, c.turn, model)] = tuple(cut)
    return out


def single_case_id(question_id: int, turn: int, model: str) -> str:
    return f"mtb1:q{question_id}:t{turn}:{model}"


def load_references() -> dict[int, tuple[tuple[str, ...], str]]:
    """question_id -> (gold answer per turn, source)."""
    _check_pinned(QUESTIONS_PATH)
    _check_pinned(GPT4_REFS_PATH)
    questions = {q["question_id"]: q for q in map(json.loads, QUESTIONS_PATH.read_text().splitlines())}
    gpt4 = {r["question_id"]: r["choices"][0]["turns"] for r in map(json.loads, GPT4_REFS_PATH.read_text().splitlines())}
    out = {}
    for qid, q in questions.items():
        if q["category"] not in REFERENCE_CATEGORIES:
            continue
        human = [t.strip() for t in q.get("reference", [])]
        if len(human) == 2 and all(human):
            out[qid] = (tuple(human), "human")
        elif qid in gpt4:
            out[qid] = (tuple(t.strip() for t in gpt4[qid]), "gpt-4")
    return out


def load_mtbench_single(split: str = "test", with_reference: bool = False) -> list[ScoreCase]:
    refs = load_references() if with_reference else {}
    cases = []
    for (qid, turn, model), conv in sorted(_answers(split).items()):
        if with_reference and qid not in refs:
            continue
        ref, src = refs.get(qid, ((), ""))
        cases.append(ScoreCase(
            case_id=single_case_id(qid, turn, model), group_id=qid,
            dataset="mtbench_reference" if with_reference else "mtbench_single",
            category=mtbench.category_for(qid), turn=turn, conversation=conv, model=model,
            reference=ref, reference_source=src, split="dev" if qid in mtbench.dev_question_ids() else "test",
        ))
    return cases


# --- HelpSteer2 --------------------------------------------------------------------
_TURN = re.compile(r"\n?<extra_id_1>(User|Assistant)\n")


def parse_helpsteer_prompt(prompt: str) -> list[Message]:
    """HelpSteer2 writes multi-turn prompts as 'text<extra_id_1>Assistant\\ntext<extra_id_1>User\\ntext'."""
    parts = _TURN.split(prompt)
    msgs = [Message("user", parts[0].strip())]
    for i in range(1, len(parts), 2):
        msgs.append(Message("user" if parts[i] == "User" else "assistant", parts[i + 1].strip()))
    return msgs


def load_helpsteer2(split: str = "test") -> list[ScoreCase]:
    _check_pinned(HELPSTEER2_PATH)
    rows = [json.loads(line) for line in gzip.open(HELPSTEER2_PATH, "rt", encoding="utf-8")]
    prompt_ids: dict[str, int] = {}
    cases = []
    for r in rows:
        pid = prompt_ids.setdefault(r["prompt"], len(prompt_ids))
        msgs = parse_helpsteer_prompt(r["prompt"]) + [Message("assistant", r["response"].strip())]
        turn = sum(m.role == "assistant" for m in msgs)
        resp_no = sum(1 for c in cases if c.group_id == pid)  # 0 or 1: each prompt has two responses
        dev = stable_unit(f"{HS2_SPLIT_SALT}:{pid}") < HS2_DEV_SHARE
        cases.append(ScoreCase(
            case_id=f"hs2:p{pid}:r{resp_no}", group_id=pid, dataset="helpsteer2",
            category="multi-turn" if turn > 1 else "single-turn", turn=turn, conversation=tuple(msgs),
            human_scores=tuple((k, float(r[k])) for k in HELPSTEER2_CRITERIA), split="dev" if dev else "test",
        ))
    if split == "all":
        return cases
    if split not in ("dev", "test"):
        raise ValueError("split must be 'dev', 'test' or 'all'")
    return [c for c in cases if c.split == split]


# --- fingerprints -------------------------------------------------------------------
def fingerprint(dataset: str) -> str:
    if dataset == "mtbench_single":
        parts = {"mtbench": mtbench.dataset_fingerprint()}
    elif dataset == "mtbench_reference":
        parts = {"mtbench": mtbench.dataset_fingerprint(), "questions": sha256_file(QUESTIONS_PATH),
                 "gpt4_refs": sha256_file(GPT4_REFS_PATH)}
    elif dataset == "helpsteer2":
        parts = {"helpsteer2": sha256_file(HELPSTEER2_PATH), "split_salt": HS2_SPLIT_SALT, "dev_share": HS2_DEV_SHARE}
    else:
        raise ValueError(f"not a score dataset: {dataset!r}")
    return sha256_obj({"builder": BUILDER_VERSION, "dataset": dataset, **parts})
