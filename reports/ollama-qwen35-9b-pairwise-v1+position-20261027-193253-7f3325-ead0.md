# Arbiter report: ollama-qwen35-9b-pairwise-v1+position

- Run: `ollama-qwen35-9b-pairwise-v1+position-20261027-193253-7f3325-ead0` (complete, 2026-10-27T19:32:53+00:00)
- Judge: `ollama:qwen3.5:9b`, template `pairwise@v1` (hash `d94eefbe027e`)
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `7f3325601380f43a`
- Bias probe: `position` v1 (cases transformed before judging; see `arbiter bias` for the bias numbers)

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 94 | 81.9% [73.5, 88.9] | 0.688 [0.543, 0.795] | 83.8% [71.1, 96.6] | 0.722 [0.482, 0.931] |
| no ties | 81 | 91.4% [84.9, 96.8] | 0.828 [0.684, 0.933] | 98.2% [93.8, 100.0] | 0.964 [0.856, 1.000] |

Human ceiling uses the 26 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 50, scored: 50 (100.0%)
- Status counts: {"ok": 50}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 54.0% | 40.0% | 6.0% |
| human | 39.4% | 47.9% | 12.8% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 41 | 87.8% [77.8, 95.5] |
| turn 2 | 40 | 95.0% [87.8, 100.0] |
| category coding | 23 | 95.7% [83.3, 100.0] |
| category extraction | 8 | 100.0% [100.0, 100.0] |
| category humanities | 9 | 100.0% [100.0, 100.0] |
| category math | 6 | 100.0% [100.0, 100.0] |
| category reasoning | 7 | 71.4% [0.0, 100.0] |
| category roleplay | 12 | 83.3% [66.7, 100.0] |
| category stem | 12 | 91.7% [40.0, 100.0] |
| category writing | 4 | 75.0% [75.0, 75.0] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 37 | 7 | 5 |
| B | 0 | 37 | 4 |
| tie | 0 | 1 | 3 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 100.0%
- Tokens: 58,454 in, 7,854 out
- Latency of fresh calls: p50 n/a, p95 n/a (0 calls)
