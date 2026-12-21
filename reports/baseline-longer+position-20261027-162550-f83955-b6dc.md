# Arbiter report: baseline-longer+position

- Run: `baseline-longer+position-20261027-162550-f83955-b6dc` (complete, 2026-10-27T16:25:50+00:00)
- Judge: `baseline:longer`
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `f839550d9d9dda9f`
- Bias probe: `position` v1 (cases transformed before judging; see `arbiter bias` for the bias numbers)

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 94 | 63.8% [51.5, 75.8] | 0.364 [0.141, 0.564] | 83.8% [71.1, 96.6] | 0.722 [0.482, 0.931] |
| no ties | 82 | 70.7% [56.5, 82.5] | 0.412 [0.120, 0.640] | 98.2% [93.8, 100.0] | 0.964 [0.856, 1.000] |

Human ceiling uses the 26 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 50, scored: 50 (100.0%)
- Status counts: {"ok": 50}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 52.0% | 46.0% | 2.0% |
| human | 39.4% | 47.9% | 12.8% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 41 | 73.2% [50.0, 92.1] |
| turn 2 | 41 | 68.3% [40.0, 86.0] |
| category coding | 23 | 87.0% [73.7, 100.0] |
| category extraction | 8 | 87.5% [0.0, 100.0] |
| category humanities | 9 | 44.4% [0.0, 100.0] |
| category math | 7 | 85.7% [0.0, 100.0] |
| category reasoning | 7 | 71.4% [0.0, 100.0] |
| category roleplay | 12 | 75.0% [33.3, 90.9] |
| category stem | 12 | 33.3% [0.0, 60.0] |
| category writing | 4 | 75.0% [75.0, 75.0] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 26 | 13 | 5 |
| B | 11 | 32 | 5 |
| tie | 0 | 0 | 2 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 0.0%
- Tokens: 0 in, 0 out
- Latency of fresh calls: p50 n/a, p95 n/a (0 calls)
