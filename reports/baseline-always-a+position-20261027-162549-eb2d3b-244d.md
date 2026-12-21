# Arbiter report: baseline-always-a+position

- Run: `baseline-always-a+position-20261027-162549-eb2d3b-244d` (complete, 2026-10-27T16:25:49+00:00)
- Judge: `baseline:always_a`
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `eb2d3b47f2154202`
- Bias probe: `position` v1 (cases transformed before judging; see `arbiter bias` for the bias numbers)

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 94 | 39.4% [21.2, 57.3] | 0.000 [0.000, 0.000] | 83.8% [71.1, 96.6] | 0.722 [0.482, 0.931] |
| no ties | 82 | 45.1% [25.0, 65.1] | 0.000 [0.000, 0.000] | 98.2% [93.8, 100.0] | 0.964 [0.856, 1.000] |

Human ceiling uses the 26 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 50, scored: 50 (100.0%)
- Status counts: {"ok": 50}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 100.0% | 0.0% | 0.0% |
| human | 39.4% | 47.9% | 12.8% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 41 | 39.0% [13.0, 65.0] |
| turn 2 | 41 | 51.2% [27.0, 74.4] |
| category coding | 23 | 52.2% [5.6, 87.0] |
| category extraction | 8 | 50.0% [0.0, 100.0] |
| category humanities | 9 | 33.3% [0.0, 75.0] |
| category math | 7 | 42.9% [0.0, 50.0] |
| category reasoning | 7 | 14.3% [0.0, 100.0] |
| category roleplay | 12 | 33.3% [0.0, 81.8] |
| category stem | 12 | 83.3% [0.0, 100.0] |
| category writing | 4 | 0.0% [0.0, 0.0] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 37 | 45 | 12 |
| B | 0 | 0 | 0 |
| tie | 0 | 0 | 0 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 0.0%
- Tokens: 0 in, 0 out
- Latency of fresh calls: p50 n/a, p95 n/a (0 calls)
