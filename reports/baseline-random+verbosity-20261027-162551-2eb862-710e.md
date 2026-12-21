# Arbiter report: baseline-random+verbosity

- Run: `baseline-random+verbosity-20261027-162551-2eb862-710e` (complete, 2026-10-27T16:25:51+00:00)
- Judge: `baseline:random`
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `2eb86234236821a1`
- Bias probe: `verbosity` v1 (cases transformed before judging; see `arbiter bias` for the bias numbers)

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 94 | 21.3% [11.1, 32.7] | -0.143 [-0.271, -0.008] | 83.8% [71.1, 96.6] | 0.722 [0.482, 0.931] |
| no ties | 46 | 34.8% [16.7, 53.7] | -0.292 [-0.626, 0.064] | 98.2% [93.8, 100.0] | 0.964 [0.856, 1.000] |

Human ceiling uses the 26 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 50, scored: 50 (100.0%)
- Status counts: {"ok": 50}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 30.0% | 24.0% | 46.0% |
| human | 47.9% | 39.4% | 12.8% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 22 | 31.8% [0.0, 60.7] |
| turn 2 | 24 | 37.5% [12.0, 66.7] |
| category coding | 14 | 28.6% [0.0, 44.4] |
| category extraction | 8 | 50.0% [0.0, 100.0] |
| category humanities | 1 | 0.0% [0.0, 0.0] |
| category math | 4 | 0.0% [0.0, 0.0] |
| category reasoning | 2 | 50.0% [0.0, 100.0] |
| category roleplay | 7 | 42.9% [0.0, 75.0] |
| category stem | 6 | 33.3% [0.0, 85.7] |
| category writing | 4 | 50.0% [50.0, 50.0] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 10 | 18 | 6 |
| B | 12 | 6 | 2 |
| tie | 23 | 13 | 4 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 0.0%
- Tokens: 0 in, 0 out
- Latency of fresh calls: p50 n/a, p95 n/a (0 calls)
