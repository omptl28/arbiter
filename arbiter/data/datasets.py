"""Which datasets exist, which judging mode each one is for, and how to load and hash it."""

from __future__ import annotations

from arbiter.data import mtbench, scoresets

# dataset name -> judging mode. A template's `mode` must match its dataset's.
MODES = {
    mtbench.DATASET_NAME: "pairwise",
    "mtbench_single": "pointwise",
    "mtbench_reference": "reference",
    "helpsteer2": "pointwise",
}


def mode_of(dataset: str) -> str:
    try:
        return MODES[dataset]
    except KeyError:
        raise ValueError(f"unknown dataset {dataset!r} (supported: {', '.join(MODES)})") from None


def is_pairwise(dataset: str) -> bool:
    return mode_of(dataset) == "pairwise"


def load(dataset: str, split: str):
    mode_of(dataset)
    if dataset == mtbench.DATASET_NAME:
        return mtbench.load_cases(split=split)
    if dataset == "helpsteer2":
        return scoresets.load_helpsteer2(split)
    return scoresets.load_mtbench_single(split, with_reference=dataset == "mtbench_reference")


def fingerprint(dataset: str) -> str:
    if dataset == mtbench.DATASET_NAME:
        return mtbench.dataset_fingerprint()
    return scoresets.fingerprint(dataset)
