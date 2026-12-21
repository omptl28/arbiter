"""Sanity checks on API key *format*, so a mixed-up .env fails before a run starts.

Only prefixes are looked at, and messages never include the key itself.
- Groq keys always start with `gsk_`.
- Google AI Studio keys have used more than one format (`AIza...`, `AQ....`), so a
  Gemini key is only flagged when it clearly belongs to another provider.
"""

from __future__ import annotations

_GOOGLE_PREFIXES = ("AIza", "AQ.")
_OTHER_PROVIDERS = {"gsk_": "a Groq key", "sk-": "an OpenAI-style key"}


def _looks_like(value: str) -> str | None:
    if value.startswith(_GOOGLE_PREFIXES):
        return "a Google (Gemini) key"
    for prefix, label in _OTHER_PROVIDERS.items():
        if value.startswith(prefix):
            return label
    return None


def key_problem(env_name: str, value: str | None) -> str | None:
    """Return a readable problem with the key in `env_name`, or None if it looks right."""
    value = (value or "").strip()
    if not value:
        return f"{env_name} is missing: add {env_name}=... to .env"
    if value[0] in "\"'" or value[-1] in "\"'":
        return f"{env_name} has quote marks around it; remove them in .env"
    other = _looks_like(value)
    if env_name == "GROQ_API_KEY" and not value.startswith("gsk_"):
        hint = f" It looks like {other}; are the keys swapped in .env?" if other else ""
        return f"{env_name} doesn't look like a Groq key (Groq keys start with gsk_).{hint}"
    if env_name == "GEMINI_API_KEY" and other and other != "a Google (Gemini) key":
        return f"{env_name} looks like {other}, not a Gemini key; are the keys swapped in .env?"
    return None
