"""Dataset loaders. Each loader turns a public dataset into `PairwiseCase` objects."""

from arbiter.data.mtbench import load_cases, select_cases

__all__ = ["load_cases", "select_cases"]
