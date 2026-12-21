"""A scripted ModelClient for tests and offline dry runs. Makes no network calls."""

from __future__ import annotations

import json
from typing import Callable

from arbiter.types import ModelResponse

Responder = Callable[[str, list[dict]], str]


def json_reply(verdict: str, confidence: float = 0.8, rationale: str = "Scripted reply.") -> str:
    return json.dumps({"rationale": rationale, "verdict": verdict, "confidence": confidence})


class FakeClient:
    """Answers with `responder(system, messages)`. Counts calls so tests can
    check that a cached re-run makes zero of them."""

    provider = "fake"
    billing = "free"

    def __init__(self, responder: Responder | None = None, model: str = "fake-judge-1", cost_per_call: float = 0.01):
        self.model = model
        self.responder = responder or (lambda system, messages: json_reply("A"))
        self.cost_per_call = cost_per_call
        self.calls = 0

    def identity(self) -> dict:
        return {"provider": self.provider, "model": self.model}

    def complete(self, system: str, messages: list[dict], key_extra: dict | None = None) -> ModelResponse:
        self.calls += 1
        text = self.responder(system, messages)
        return ModelResponse(
            text=text,
            input_tokens=len(system + "".join(m["content"] for m in messages)) // 4,
            output_tokens=len(text) // 4,
            cost_usd=self.cost_per_call,
            latency_s=0.0,
            stop_reason="end_turn",
            model=self.model,
        )
