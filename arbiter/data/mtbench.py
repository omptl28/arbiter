"""MT-Bench human judgments loader.

Source: lmsys/mt_bench_human_judgments on Hugging Face (Zheng et al., 2023).
Each raw row is one expert's vote on one comparison: a question, two models'
two-turn conversations, which turn was judged, and the winner.

What this module does to the raw rows:

1. Groups votes into cases. A case is (question, turn, unordered model pair).
   Several experts often voted on the same case; all their votes are kept.
2. Fixes the presentation order. The raw rows list the two models in
   inconsistent order. We pick the order shown to the judge with a hash of the
   case id, so it is random-looking but fixed, and independent of which model
   is stronger. (Alphabetical order would always show e.g. alpaca-13b first,
   which would mix up position bias with model quality.)
3. Converts every human vote into presentation space ("A", "B", "tie").
4. Assigns a dev/test split by question, stratified by category. Prompt tuning
   may only look at dev; reported numbers come from test. Splitting by
   question (not by case) keeps all cases of one prompt on the same side, so
   nothing about a test prompt leaks into tuning.
"""

from __future__ import annotations

import json
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from arbiter.hashing import sha256_file, sha256_text, stable_unit
from arbiter.types import HumanVote, Message, PairwiseCase

DATASET_NAME = "mtbench_human"
SOURCE_URL = (
    "https://huggingface.co/api/datasets/lmsys/mt_bench_human_judgments/"
    "parquet/default/human/0.parquet"
)
# Checksum of the file this project was built against (downloaded 2026-10-26).
# If Hugging Face ever re-exports the file, fetch() warns instead of silently
# changing the benchmark underneath you.
EXPECTED_SHA256 = "4877bc46a40929f4082c3c79593700fb897b1d6c7f4c473032694a01322f5769"

RAW_PATH = Path("data/raw/mt_bench_human.parquet")
PROCESSED_PATH = Path("data/processed/mtbench_human.jsonl")

# Salts for the deterministic hashes. Changing one changes the split or the
# presentation order, so treat them like versions.
SPLIT_SALT = "arbiter-split-v1"
ORDER_SALT = "arbiter-order-v1"
DEV_QUESTIONS_PER_CATEGORY = 3  # of 10 per category -> 24 dev, 56 test questions

# MT-Bench has 80 questions, 10 per category, in fixed id ranges.
CATEGORIES = [
    (81, 90, "writing"),
    (91, 100, "roleplay"),
    (101, 110, "reasoning"),
    (111, 120, "math"),
    (121, 130, "coding"),
    (131, 140, "extraction"),
    (141, 150, "stem"),
    (151, 160, "humanities"),
]


def category_for(question_id: int) -> str:
    for lo, hi, name in CATEGORIES:
        if lo <= question_id <= hi:
            return name
    raise ValueError(f"question_id {question_id} is outside MT-Bench's 81-160 range")


def dev_question_ids() -> set[int]:
    """The 3 questions per category reserved for prompt tuning."""
    dev: set[int] = set()
    for lo, hi, _ in CATEGORIES:
        qids = sorted(range(lo, hi + 1), key=lambda q: stable_unit(f"{SPLIT_SALT}:{q}"))
        dev.update(qids[:DEV_QUESTIONS_PER_CATEGORY])
    return dev


def make_case_id(question_id: int, turn: int, model_x: str, model_y: str) -> str:
    m1, m2 = sorted([model_x, model_y])
    return f"mtb:q{question_id}:t{turn}:{m1}|{m2}"


def _winner_to_model(winner: str, model_a: str, model_b: str) -> str | None:
    """Raw winner field -> winning model name, or None for a tie."""
    if winner == "model_a":
        return model_a
    if winner == "model_b":
        return model_b
    if winner.startswith("tie"):  # "tie" and "tie (bothbad)"
        return None
    raise ValueError(f"unknown winner value: {winner!r}")


def _conv(raw) -> tuple[Message, ...]:
    return tuple(Message(role=str(m["role"]), content=str(m["content"])) for m in raw)


def build_cases(rows: list[dict]) -> list[PairwiseCase]:
    """Group raw vote rows into cases. Pure function, so it is easy to test."""
    dev_qids = dev_question_ids()
    grouped: dict[str, list[dict]] = defaultdict(list)
    conversations: dict[tuple[int, str], tuple[Message, ...]] = {}

    for r in rows:
        qid, turn = int(r["question_id"]), int(r["turn"])
        grouped[make_case_id(qid, turn, r["model_a"], r["model_b"])].append(r)
        for model, conv in ((r["model_a"], r["conversation_a"]), (r["model_b"], r["conversation_b"])):
            c = _conv(conv)
            prev = conversations.setdefault((qid, model), c)
            if prev != c:
                raise ValueError(f"model {model} has two different conversations for question {qid}")

    cases = []
    for case_id, votes in grouped.items():
        first = votes[0]
        qid, turn = int(first["question_id"]), int(first["turn"])
        m1, m2 = sorted([first["model_a"], first["model_b"]])
        # Deterministic coin flip decides which model the judge sees first.
        a, b = (m1, m2) if stable_unit(f"{ORDER_SALT}:{case_id}") < 0.5 else (m2, m1)

        human_votes = []
        for v in sorted(votes, key=lambda v: v["judge"]):
            winner = _winner_to_model(v["winner"], v["model_a"], v["model_b"])
            label = "tie" if winner is None else ("A" if winner == a else "B")
            human_votes.append(HumanVote(annotator=v["judge"], label=label))

        cases.append(
            PairwiseCase(
                case_id=case_id,
                question_id=qid,
                turn=turn,
                category=category_for(qid),
                model_a=a,
                model_b=b,
                conversation_a=conversations[(qid, a)],
                conversation_b=conversations[(qid, b)],
                human_votes=tuple(human_votes),
                split="dev" if qid in dev_qids else "test",
            )
        )
    cases.sort(key=lambda c: c.case_id)
    return cases


def fetch(raw_path: Path = RAW_PATH, processed_path: Path = PROCESSED_PATH, force: bool = False) -> dict:
    """Download the raw parquet (if needed), build cases, and write them as JSONL."""
    import pandas as pd  # imported here so the rest of the package loads without pandas

    raw_path.parent.mkdir(parents=True, exist_ok=True)
    if force or not raw_path.exists():
        print(f"Downloading {SOURCE_URL}")
        urllib.request.urlretrieve(SOURCE_URL, raw_path)
    digest = sha256_file(raw_path)
    if digest != EXPECTED_SHA256:
        print(
            f"WARNING: {raw_path} checksum {digest[:12]} differs from the pinned "
            f"{EXPECTED_SHA256[:12]}. The upstream file changed; numbers may not match earlier runs."
        )

    df = pd.read_parquet(raw_path)
    rows = df.to_dict(orient="records")
    cases = build_cases(rows)

    processed_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(c.to_dict(), sort_keys=True, ensure_ascii=False) for c in cases]
    processed_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    manifest = {
        "dataset": DATASET_NAME,
        "source_url": SOURCE_URL,
        "raw_sha256": digest,
        "raw_rows": len(rows),
        "cases": len(cases),
        "processed_sha256": dataset_fingerprint(processed_path),
        "split_salt": SPLIT_SALT,
        "order_salt": ORDER_SALT,
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    processed_path.with_suffix(".manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def dataset_fingerprint(path: Path = PROCESSED_PATH) -> str:
    """Hash of the processed cases file. Goes into every run's fingerprint."""
    return sha256_text(path.read_text(encoding="utf-8"))


def load_cases(path: Path = PROCESSED_PATH, split: str = "all") -> list[PairwiseCase]:
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Run `arbiter data fetch` first.")
    cases = [PairwiseCase.from_dict(json.loads(line)) for line in path.read_text().splitlines() if line]
    if split != "all":
        if split not in ("dev", "test"):
            raise ValueError("split must be 'dev', 'test' or 'all'")
        cases = [c for c in cases if c.split == split]
    return cases


def select_groups(cases: list, n_groups: int, seed: str = "groups-v1") -> list:
    """Every case of `n_groups` questions (or prompts), drawn by a fixed hash. Nested like select_cases."""
    if n_groups <= 0:
        return cases
    key = (lambda c: c.group_id) if cases and hasattr(cases[0], "group_id") else (lambda c: c.question_id)
    ids = sorted({key(c) for c in cases}, key=lambda g: stable_unit(f"{seed}:{g}"))[:n_groups]
    keep = set(ids)
    return [c for c in cases if key(c) in keep]


def select_cases(cases: list[PairwiseCase], limit: int = 0, seed: str = "sample-v1") -> list[PairwiseCase]:
    """A fixed pseudo-random subset of `limit` cases (all of them when limit <= 0).

    Taking the first N by id would only ever pick the writing questions, so we
    order by a hash instead. The same limit always gives the same cases, and a
    larger limit is a superset of a smaller one.
    """
    ordered = sorted(cases, key=lambda c: stable_unit(f"{seed}:{c.case_id}"))
    return ordered if limit <= 0 else ordered[:limit]
