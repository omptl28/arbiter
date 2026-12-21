"""Shared fixtures: small synthetic MT-Bench-shaped rows, so tests need no network."""

from __future__ import annotations

import pytest

from arbiter.config import DatasetConfig, JudgeConfig, RunConfig, RuntimeConfig
from arbiter.data.mtbench import build_cases


def conv(q1: str, a1: str, q2: str = "Follow-up?", a2: str = "Second answer.") -> list[dict]:
    return [
        {"role": "user", "content": q1},
        {"role": "assistant", "content": a1},
        {"role": "user", "content": q2},
        {"role": "assistant", "content": a2},
    ]


def row(qid, model_a, model_b, winner, judge, turn=1, answers=None):
    answers = answers or {}
    return {
        "question_id": qid,
        "model_a": model_a,
        "model_b": model_b,
        "winner": winner,
        "judge": judge,
        "turn": turn,
        "conversation_a": conv(f"Question {qid}", answers.get(model_a, f"{model_a} says hi")),
        "conversation_b": conv(f"Question {qid}", answers.get(model_b, f"{model_b} says hi")),
    }


@pytest.fixture
def raw_rows():
    """24 questions spread over all 8 categories, 3 models, mixed vote patterns."""
    rows = []
    qids = [81, 85, 91, 95, 101, 105, 111, 115, 121, 125, 131, 135, 141, 145, 151, 155,
            83, 93, 103, 113, 123, 133, 143, 153]
    for i, q in enumerate(qids):
        rows.append(row(q, "gpt-4", "llama-13b", "model_a", "expert_1"))
        rows.append(row(q, "llama-13b", "gpt-4", "model_b", "expert_2"))  # same case, flipped order
        rows.append(row(q, "gpt-4", "llama-13b", "tie" if i % 3 == 0 else "model_a", "expert_3"))
        rows.append(row(q, "vicuna-13b-v1.2", "gpt-4", "model_a" if i % 2 else "model_b", "author_1", turn=2))
    return rows


@pytest.fixture
def cases(raw_rows):
    return build_cases(raw_rows)


@pytest.fixture
def runtime(tmp_path):
    return RuntimeConfig(concurrency=4, results_db=str(tmp_path / "results.sqlite"),
                         cache_db=str(tmp_path / "cache.sqlite"))


@pytest.fixture
def fake_cfg(runtime):
    return RunConfig(
        name="test-fake",
        dataset=DatasetConfig(split="all"),
        judge=JudgeConfig(kind="llm", provider="fake", model="fake-judge-1", template="pairwise@v1"),
        runtime=runtime,
    )
