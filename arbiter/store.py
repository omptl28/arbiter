"""Result store: runs and their verdicts, in SQLite.

SQLite is enough for development (one file, no server). The SQL is kept
plain so it can move to Postgres later without a redesign.

Tables
  runs      one row per benchmark run: config, fingerprint, the exact case list
  verdicts  one row per (run, case, variant): the judge's answer, tokens, cost
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from arbiter.types import Verdict

DONE_STATUSES = ("ok", "parse_failed", "refused")  # "error" is retried on resume

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    config_json TEXT NOT NULL,
    judge_name TEXT NOT NULL,
    judge_json TEXT NOT NULL,
    dataset TEXT NOT NULL,
    dataset_hash TEXT NOT NULL,
    split TEXT NOT NULL,
    case_ids_json TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    finished_at TEXT,
    wall_time_s REAL
);
CREATE TABLE IF NOT EXISTS verdicts (
    run_id TEXT NOT NULL REFERENCES runs(run_id),
    case_id TEXT NOT NULL,
    variant TEXT NOT NULL DEFAULT 'base',
    status TEXT NOT NULL,
    verdict TEXT,
    confidence REAL,
    rationale TEXT,
    attempts INTEGER,
    cached INTEGER,
    input_tokens INTEGER,
    output_tokens INTEGER,
    cost_usd REAL,
    marginal_cost_usd REAL,
    latency_s REAL,
    cache_keys_json TEXT,
    error TEXT,
    raw_response TEXT,
    judged_at TEXT,
    PRIMARY KEY (run_id, case_id, variant)
);
"""

_VERDICT_COLS = (
    "case_id", "variant", "status", "verdict", "confidence", "rationale", "attempts", "cached",
    "input_tokens", "output_tokens", "cost_usd", "marginal_cost_usd", "latency_s", "error", "raw_response",
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ResultStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(_SCHEMA)
        cols = {r[1] for r in self.conn.execute("PRAGMA table_info(verdicts)")}
        if "scores_json" not in cols:  # Week 4: score modes. Older databases get the column added.
            self.conn.execute("ALTER TABLE verdicts ADD COLUMN scores_json TEXT")
        self.conn.commit()

    # --- runs --------------------------------------------------------------
    def create_run(self, run_id: str, name: str, fingerprint: str, config: dict, judge_name: str,
                   judge: dict, dataset: str, dataset_hash: str, split: str, case_ids: list[str]) -> None:
        self.conn.execute(
            "INSERT INTO runs (run_id, name, fingerprint, config_json, judge_name, judge_json, dataset, "
            "dataset_hash, split, case_ids_json, status, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (run_id, name, fingerprint, json.dumps(config, sort_keys=True), judge_name,
             json.dumps(judge, sort_keys=True), dataset, dataset_hash, split, json.dumps(case_ids),
             "running", _now()),
        )
        self.conn.commit()

    def get_run(self, run_id: str) -> dict:
        row = self.conn.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        if row is None:
            raise KeyError(f"no run with id {run_id!r}")
        d = dict(row)
        d["config"] = json.loads(d.pop("config_json"))
        d["judge"] = json.loads(d.pop("judge_json"))
        d["case_ids"] = json.loads(d.pop("case_ids_json"))
        return d

    def run_mode(self, run_id: str) -> str:
        """"pairwise" for MT-Bench pairwise runs, otherwise the score dataset's mode."""
        from arbiter.data import datasets

        return datasets.mode_of(self.get_run(run_id)["dataset"])

    def run_variant(self, run_id: str) -> str:
        """The verdict variant a run stores: "base", or a probe's ("swapped", "padded")."""
        from arbiter.probes import probe_from_config

        return probe_from_config(self.get_run(run_id)["config"].get("probe")).variant

    def list_runs(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT r.run_id, r.name, r.judge_name, r.split, r.status, r.created_at, r.fingerprint, "
            "COUNT(v.case_id) AS n_verdicts, COALESCE(SUM(v.marginal_cost_usd), 0) AS marginal_cost_usd "
            "FROM runs r LEFT JOIN verdicts v ON v.run_id = r.run_id GROUP BY r.run_id ORDER BY r.created_at, r.rowid"
        ).fetchall()
        return [dict(r) for r in rows]

    def finish_run(self, run_id: str, status: str, wall_time_s: float) -> None:
        self.conn.execute(
            "UPDATE runs SET status = ?, finished_at = ?, wall_time_s = COALESCE(wall_time_s, 0) + ? WHERE run_id = ?",
            (status, _now(), wall_time_s, run_id),
        )
        self.conn.commit()

    # --- verdicts ------------------------------------------------------------
    def save_verdict(self, run_id: str, v: Verdict) -> None:
        values = [getattr(v, c) for c in _VERDICT_COLS]
        values[_VERDICT_COLS.index("cached")] = int(v.cached)
        self.conn.execute(
            f"INSERT OR REPLACE INTO verdicts (run_id, {', '.join(_VERDICT_COLS)}, cache_keys_json, judged_at, "
            f"scores_json) VALUES ({', '.join('?' * (len(_VERDICT_COLS) + 4))})",
            (run_id, *values, json.dumps(v.cache_keys), _now(),
             None if v.scores is None else json.dumps(v.scores, sort_keys=True)),
        )
        self.conn.commit()

    def verdicts(self, run_id: str, variant: str = "base") -> list[Verdict]:
        rows = self.conn.execute(
            "SELECT * FROM verdicts WHERE run_id = ? AND variant = ? ORDER BY case_id", (run_id, variant)
        ).fetchall()
        out = []
        for r in rows:
            d = {c: r[c] for c in _VERDICT_COLS}
            d["cached"] = bool(d["cached"])
            d["cache_keys"] = json.loads(r["cache_keys_json"] or "[]")
            d["scores"] = json.loads(r["scores_json"]) if r["scores_json"] else None
            out.append(Verdict(**d))
        return out

    def done_case_ids(self, run_id: str, variant: str = "base") -> set[str]:
        rows = self.conn.execute(
            f"SELECT case_id FROM verdicts WHERE run_id = ? AND variant = ? AND status IN "
            f"({', '.join('?' * len(DONE_STATUSES))})",
            (run_id, variant, *DONE_STATUSES),
        ).fetchall()
        return {r[0] for r in rows}

    def close(self) -> None:
        self.conn.close()
