"""Key-format checks: a mixed-up .env should fail before any run exists, and the
message must never contain the key itself."""

import pytest

from arbiter.judges.base import JudgeCallError
from arbiter.judges.gemini_client import GeminiClient
from arbiter.judges.groq_client import GroqClient
from arbiter.judges.keys import key_problem

GROQ = "gsk_" + "a" * 52
GOOGLE_OLD = "AIza" + "b" * 35
GOOGLE_NEW = "AQ." + "c" * 50


@pytest.mark.parametrize("var,value", [("GROQ_API_KEY", GROQ), ("GEMINI_API_KEY", GOOGLE_OLD),
                                       ("GEMINI_API_KEY", GOOGLE_NEW), ("GEMINI_API_KEY", "x" * 39)])
def test_good_keys_pass(var, value):
    assert key_problem(var, value) is None


@pytest.mark.parametrize("var,value,needle", [
    ("GROQ_API_KEY", "", "missing"),
    ("GROQ_API_KEY", GOOGLE_NEW, "swapped"),
    ("GROQ_API_KEY", "abc", "start with gsk_"),
    ("GEMINI_API_KEY", GROQ, "swapped"),
    ("GEMINI_API_KEY", "sk-" + "d" * 40, "OpenAI"),
    ("GEMINI_API_KEY", '"' + GOOGLE_OLD + '"', "quote"),
])
def test_bad_keys_flagged_without_leaking(var, value, needle):
    problem = key_problem(var, value)
    assert problem and needle in problem
    if len(value) > 5:
        assert value.strip('"') not in problem  # never echo the key


def test_swapped_keys_stop_preflight(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", GOOGLE_NEW)
    monkeypatch.setenv("GEMINI_API_KEY", GROQ)
    with pytest.raises(JudgeCallError, match="swapped"):
        GroqClient().preflight()
    with pytest.raises(JudgeCallError, match="swapped"):
        GeminiClient(requests_per_minute=0).preflight()


def test_correct_keys_pass_preflight(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", GROQ)
    monkeypatch.setenv("GEMINI_API_KEY", GOOGLE_OLD)
    GroqClient().preflight()
    GeminiClient(requests_per_minute=0).preflight()
