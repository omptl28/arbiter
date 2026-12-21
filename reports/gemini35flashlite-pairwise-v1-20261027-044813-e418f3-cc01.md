# Arbiter report: gemini35flashlite-pairwise-v1

- Run: `gemini35flashlite-pairwise-v1-20261027-044813-e418f3-cc01` (complete, 2026-10-27T04:48:13+00:00)
- Judge: `gemini:gemini-3.5-flash-lite`, template `pairwise@v1` (hash `d94eefbe027e`)
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `e418f3da318277ce`

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 94 | 85.1% [77.4, 91.6] | 0.744 [0.609, 0.849] | 83.8% [71.1, 96.6] | 0.722 [0.482, 0.931] |
| no ties | 81 | 93.8% [88.4, 98.5] | 0.877 [0.747, 0.968] | 98.2% [93.8, 100.0] | 0.964 [0.856, 1.000] |

Human ceiling uses the 26 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 50, scored: 50 (100.0%)
- Status counts: {"ok": 50}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 44.0% | 48.0% | 8.0% |
| human | 47.9% | 39.4% | 12.8% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 41 | 92.7% [83.8, 100.0] |
| turn 2 | 40 | 95.0% [87.8, 100.0] |
| category coding | 23 | 95.7% [83.3, 100.0] |
| category extraction | 8 | 100.0% [100.0, 100.0] |
| category humanities | 9 | 100.0% [100.0, 100.0] |
| category math | 6 | 100.0% [100.0, 100.0] |
| category reasoning | 7 | 85.7% [0.0, 100.0] |
| category roleplay | 12 | 83.3% [66.7, 100.0] |
| category stem | 12 | 100.0% [100.0, 100.0] |
| category writing | 4 | 75.0% [75.0, 75.0] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 40 | 0 | 3 |
| B | 5 | 36 | 5 |
| tie | 0 | 1 | 4 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 10.0%
- Tokens: 57,146 in, 16,758 out
- Latency of fresh calls: p50 1.48s, p95 3.43s (45 calls)
