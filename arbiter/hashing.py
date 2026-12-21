"""Deterministic hashing helpers.

Everything that must be reproducible (cache keys, run fingerprints, data splits,
presentation order) goes through these functions, so the same inputs always
produce the same outputs on any machine.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def canonical_json(obj: Any) -> str:
    """JSON with sorted keys and no extra whitespace: one string per value."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_obj(obj: Any) -> str:
    return sha256_text(canonical_json(obj))


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def stable_unit(key: str) -> float:
    """Map a string to a float in [0, 1), the same on every run and machine.

    Python's built-in hash() is salted per process, so it cannot be used here.
    """
    return int(sha256_text(key)[:15], 16) / float(16**15)
