# Arbiter report: gemini35flashlite-pairwise-v1

- Run: `gemini35flashlite-pairwise-v1-20261029-162057-a4e146-6a19` (complete, 2026-10-29T16:20:57+00:00)
- Judge: `gemini:gemini-3.5-flash-lite`, template `pairwise@v1` (hash `d94eefbe027e`)
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `a4e14673d774a66b`

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 339 | 77.9% [73.1, 82.4] | 0.629 [0.558, 0.696] | 78.5% [69.9, 86.5] | 0.633 [0.488, 0.758] |
| no ties | 275 | 90.5% [86.3, 94.4] | 0.809 [0.720, 0.886] | 89.6% [80.6, 96.7] | 0.786 [0.602, 0.927] |

Human ceiling uses the 97 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 180, scored: 180 (100.0%)
- Status counts: {"ok": 180}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 46.7% | 44.4% | 8.9% |
| human | 49.6% | 33.9% | 16.5% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 141 | 91.5% [86.4, 95.8] |
| turn 2 | 134 | 89.6% [83.7, 94.8] |
| category coding | 36 | 94.4% [85.2, 100.0] |
| category extraction | 28 | 96.4% [85.7, 100.0] |
| category humanities | 41 | 95.1% [86.9, 100.0] |
| category math | 35 | 97.1% [86.4, 100.0] |
| category reasoning | 23 | 78.3% [47.4, 95.7] |
| category roleplay | 43 | 83.7% [75.0, 92.1] |
| category stem | 37 | 94.6% [81.0, 100.0] |
| category writing | 32 | 81.2% [67.6, 96.7] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 141 | 6 | 17 |
| B | 20 | 108 | 24 |
| tie | 7 | 1 | 15 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 27.8%
- Tokens: 198,559 in, 67,921 out
- Latency of fresh calls: p50 20.00s, p95 46.15s (130 calls)
