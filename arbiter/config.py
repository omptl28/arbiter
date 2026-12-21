"""Run configuration, loaded from a TOML file in configs/.

A config fully describes a benchmark run: which data, which judge, which
template, which settings. Commit configs to git. A run's fingerprint is a hash
of the dataset settings, the dataset hash, and the judge's own description
(model identity, template hash, retries), so the same config on the same data
always means the same experiment.
"""

from __future__ import annotations

import tomllib
from dataclasses import asdict, dataclass, field
from pathlib import Path

from arbiter.hashing import sha256_obj
from arbiter.probes import ProbeConfig


@dataclass
class DatasetConfig:
    name: str = "mtbench_human"
    split: str = "test"  # dev | test | all
    limit: int = 0  # 0 = every case in the split
    groups: int = 0  # >0: keep every case of N questions/prompts drawn by a fixed hash (score-mode samples)


@dataclass
class JudgeConfig:
    kind: str = "llm"  # llm | baseline
    # --- llm judges (all providers) ---
    provider: str = "gemini"  # gemini | groq | ollama | fake
    model: str = "gemini-3.8-flash"
    template: str = "pairwise@v1"
    max_tokens: int = 8192  # output cap; thinking tokens count toward it
    max_parse_retries: int = 2
    # --- provider-specific ---
    thinking_level: str | None = "medium"  # gemini: minimal | low | medium | high
    requests_per_minute: float = 8  # gemini / groq: stay under the free per-minute limit
    reasoning_effort: str | None = "low"  # groq gpt-oss: low | medium | high
    base_url: str = "http://localhost:11434"  # ollama
    num_ctx: int = 8192  # ollama context window
    think: bool | None = False  # ollama: let thinking models think
    # --- baseline judges (seed is also the Ollama sampling seed) ---
    strategy: str = "random"
    seed: int = 0


@dataclass
class RuntimeConfig:
    concurrency: int = 2
    results_db: str = "store/results.sqlite"
    cache_db: str = "store/cache.sqlite"
    # Free-only lock. A paid provider refuses to run unless this is true.
    allow_paid: bool = False
    # Reproduction runs: never call a model; a call missing from the cache becomes an error.
    cache_only: bool = False


@dataclass
class RunConfig:
    name: str
    dataset: DatasetConfig = field(default_factory=DatasetConfig)
    judge: JudgeConfig = field(default_factory=JudgeConfig)
    runtime: RuntimeConfig = field(default_factory=RuntimeConfig)
    probe: ProbeConfig = field(default_factory=ProbeConfig)  # Week 3 bias probes; "none" = base run

    def to_dict(self) -> dict:
        return asdict(self)

    def fingerprint(self, dataset_hash: str, judge_description: dict) -> str:
        """Runtime settings (paths, concurrency) don't change results, so they're
        left out. The judge description holds exactly the settings that do."""
        ds = asdict(self.dataset)
        if not ds["groups"]:  # older runs had no such field; keep their fingerprints
            ds.pop("groups")
        parts = {
            "dataset": ds,
            "dataset_hash": dataset_hash,
            "judge": judge_description,
        }
        if self.probe.active:  # base runs keep the fingerprint they always had
            parts["probe"] = self.probe.describe()
        return sha256_obj(parts)


def load_config(path: str | Path) -> RunConfig:
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    known = {"name", "dataset", "judge", "runtime", "probe"}
    unknown = set(data) - known
    if unknown:
        raise ValueError(f"unknown config section(s) in {path}: {sorted(unknown)}")
    return RunConfig(
        name=data.get("name", Path(path).stem),
        dataset=DatasetConfig(**data.get("dataset", {})),
        judge=JudgeConfig(**data.get("judge", {})),
        runtime=RuntimeConfig(**data.get("runtime", {})),
        probe=ProbeConfig(**data.get("probe", {})),
    )


def apply_overrides(cfg: RunConfig, limit: int | None = None, groups: int | None = None, split: str | None = None,
                    dataset: str | None = None, probe: str | None = None, concurrency: int | None = None,
                    cache_only: bool = False) -> RunConfig:
    """The `arbiter run` command-line overrides, shared with `arbiter benchmark`."""
    if limit is not None:
        cfg.dataset.limit = limit
    if groups is not None:
        cfg.dataset.groups = groups
    if split:
        cfg.dataset.split = split
    if dataset:
        cfg.dataset.name = dataset
    if concurrency:
        cfg.runtime.concurrency = concurrency
    if cache_only:
        cfg.runtime.cache_only = True
    if probe:
        from arbiter.probes import ProbeConfig

        cfg.probe = ProbeConfig(kind=probe)
        cfg.name = f"{cfg.name}+{probe}"
    return cfg
