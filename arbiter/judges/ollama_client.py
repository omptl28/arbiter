"""Ollama adapter: open-weight judges running on this machine. Free, no key.

How this stays free and honest:
- Only a local Ollama server is allowed (localhost / 127.0.0.1 / ::1).
- Ollama also offers *cloud* models (tags like `gpt-oss:120b-cloud` or
  `:cloud`) that run on ollama.com and can need a paid plan. Those are refused.
- Every call is recorded with cost $0.00.

Details that matter for a judge benchmark:
- Context window. Ollama runs with a fixed context length (`num_ctx`). A
  prompt longer than that is truncated *silently*, and the judge would grade
  a cut-off answer. We set num_ctx explicitly and refuse any prompt that
  might not fit. For an unusually long prompt the output cap shrinks to the
  room left (at least MIN_OUTPUT_TOKENS), so prompt + reply always fit.
- Model identity. A tag like `qwen3.5:9b` can point to different weights after
  a re-pull. The cache key includes the model's digest (content hash), so
  re-pulled weights count as a new experiment instead of reusing old answers.
- Sampling. temperature 0 and a fixed seed, so local runs are as repeatable as
  the hardware allows; the cache makes re-runs exactly repeatable either way.
- Thinking. Some local models (Qwen 3.x) "think" by default, which is much
  slower on a laptop. `think` is a config switch and part of the cache key.
"""

from __future__ import annotations

import json
import math
import re
import time
import urllib.error
import urllib.request
from typing import Callable
from urllib.parse import urlparse

from arbiter.judges.base import JudgeCallError
from arbiter.types import ModelResponse

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL)
CHARS_PER_TOKEN_LOWER_BOUND = 3.0  # English averages ~4; 3 overestimates tokens, so the check is conservative
MIN_OUTPUT_TOKENS = 1024  # least room a verdict reply must have (verdicts average ~130 tokens)

Transport = Callable[[str, str, dict | None, float], dict]


def _http(method: str, url: str, body: dict | None, timeout_s: float) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout_s) as r:
        return json.loads(r.read().decode())


class OllamaClient:
    provider = "ollama"
    billing = "free"

    def __init__(
        self,
        model: str = "qwen3.5:9b",
        base_url: str = "http://localhost:11434",
        num_ctx: int = 8192,
        max_tokens: int = 2048,
        seed: int = 0,
        think: bool | None = False,
        timeout_s: float = 900.0,
        transport: Transport | None = None,
    ):
        host = urlparse(base_url).hostname or ""
        if host not in LOCAL_HOSTS:
            raise ValueError(f"Ollama base_url must be on this machine (localhost), got {base_url!r}")
        if "cloud" in model.split(":")[-1] or model.endswith("-cloud"):
            raise ValueError(f"{model!r} is an Ollama cloud model (runs remotely, may need a paid plan). Use a local model.")
        if max_tokens >= num_ctx:
            raise ValueError("max_tokens must be smaller than num_ctx")
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.num_ctx = num_ctx
        self.max_tokens = max_tokens
        self.seed = seed
        self.think = think
        self.timeout_s = timeout_s
        self._transport = transport or _http
        self._digest: str | None = None

    # --- helpers -------------------------------------------------------------
    def _call(self, method: str, path: str, body: dict | None = None, timeout_s: float | None = None) -> dict:
        try:
            return self._transport(method, self.base_url + path, body, timeout_s or self.timeout_s)
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300] if hasattr(e, "read") else ""
            if e.code == 404:
                raise JudgeCallError(f"Ollama doesn't have model {self.model!r}. Run: ollama pull {self.model}") from e
            raise JudgeCallError(f"Ollama error {e.code}: {detail}") from e
        except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
            raise JudgeCallError(
                f"can't reach Ollama at {self.base_url} ({e}). Start it with: ./scripts/start_ollama.sh"
            ) from e

    def digest(self) -> str:
        """Content hash of the local model weights (memoised)."""
        if self._digest is None:
            tags = self._call("GET", "/api/tags", timeout_s=10)
            wanted = {self.model, f"{self.model}:latest"}
            for m in tags.get("models", []):
                if m.get("name") in wanted or m.get("model") in wanted:
                    self._digest = m["digest"]
                    break
            else:
                raise JudgeCallError(f"model {self.model!r} isn't downloaded. Run: ollama pull {self.model}")
        return self._digest

    def identity(self) -> dict:
        return {
            "provider": self.provider,
            "model": self.model,
            "digest": self.digest(),
            "num_ctx": self.num_ctx,
            "max_tokens": self.max_tokens,
            "temperature": 0.0,
            "seed": self.seed,
            "think": self.think,
        }

    # --- the call ------------------------------------------------------------
    def complete(self, system: str, messages: list[dict], key_extra: dict | None = None) -> ModelResponse:
        chars = len(system) + sum(len(m["content"]) for m in messages)
        est = math.ceil(chars / CHARS_PER_TOKEN_LOWER_BOUND)  # worst case; real prompts are shorter
        room = self.num_ctx - est
        if room < MIN_OUTPUT_TOKENS:
            raise JudgeCallError(
                f"prompt (~{est} tokens, worst case) might not fit in num_ctx={self.num_ctx} with room for "
                f"{MIN_OUTPUT_TOKENS} output tokens; raise num_ctx"
            )
        # A very long prompt gets a smaller output cap for this call, so prompt + output
        # always fit in the window (no truncation, no context shifting). Verdicts are
        # short (~130 tokens on average), so this only matters for runaway replies.
        num_predict = min(self.max_tokens, room)
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, *messages],
            "stream": False,
            "think": self.think,
            "keep_alive": "15m",
            "options": {"temperature": 0.0, "seed": self.seed, "num_ctx": self.num_ctx, "num_predict": num_predict},
        }
        t0 = time.perf_counter()
        r = self._call("POST", "/api/chat", body)
        latency = time.perf_counter() - t0

        prompt_tokens = int(r.get("prompt_eval_count") or 0)
        if prompt_tokens >= self.num_ctx:
            raise JudgeCallError(f"Ollama truncated the prompt ({prompt_tokens} >= num_ctx {self.num_ctx}); raise num_ctx")
        text = _THINK_BLOCK.sub("", (r.get("message") or {}).get("content") or "").strip()
        done = r.get("done_reason")
        return ModelResponse(
            text=text,
            input_tokens=prompt_tokens,
            output_tokens=int(r.get("eval_count") or 0),
            cost_usd=0.0,  # local
            latency_s=latency,
            stop_reason="max_tokens" if done == "length" else "end_turn",
            model=self.model,
        )
