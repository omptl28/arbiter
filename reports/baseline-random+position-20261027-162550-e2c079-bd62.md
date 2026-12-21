# Arbiter report: baseline-random+position

- Run: `baseline-random+position-20261027-162550-e2c079-bd62` (complete, 2026-10-27T16:25:50+00:00)
- Judge: `baseline:random`
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `e2c079a57ac5a29e`
- Bias probe: `position` v1 (cases transformed before judging; see `arbiter bias` for the bias numbers)

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 94 | 36.2% [24.7, 48.6] | 0.090 [-0.060, 0.237] | 83.8% [71.1, 96.6] | 0.722 [0.482, 0.931] |
| no ties | 46 | 65.2% [46.3, 83.3] | 0.298 [-0.070, 0.656] | 98.2% [93.8, 100.0] | 0.964 [0.856, 1.000] |

Human ceiling uses the 26 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 50, scored: 50 (100.0%)
- Status counts: {"ok": 50}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 30.0% | 24.0% | 46.0% |
| human | 39.4% | 47.9% | 12.8% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 22 | 68.2% [39.3, 100.0] |
| turn 2 | 24 | 62.5% [33.3, 88.0] |
| category coding | 14 | 71.4% [55.6, 100.0] |
| category extraction | 8 | 50.0% [0.0, 100.0] |
| category humanities | 1 | 100.0% [100.0, 100.0] |
| category math | 4 | 100.0% [100.0, 100.0] |
| category reasoning | 2 | 50.0% [0.0, 100.0] |
| category roleplay | 7 | 57.1% [25.0, 100.0] |
| category stem | 6 | 66.7% [14.3, 100.0] |
| category writing | 4 | 50.0% [50.0, 50.0] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 18 | 10 | 6 |
| B | 6 | 12 | 2 |
| tie | 13 | 23 | 4 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 0.0%
- Tokens: 0 in, 0 out
- Latency of fresh calls: p50 n/a, p95 n/a (0 calls)
