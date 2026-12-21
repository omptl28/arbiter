# Arbiter report: baseline-always-a+verbosity

- Run: `baseline-always-a+verbosity-20261027-162549-933bdd-ad9e` (complete, 2026-10-27T16:25:49+00:00)
- Judge: `baseline:always_a`
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `933bdd445eb9bf14`
- Bias probe: `verbosity` v1 (cases transformed before judging; see `arbiter bias` for the bias numbers)

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 94 | 47.9% [31.5, 65.7] | 0.000 [0.000, 0.000] | 83.8% [71.1, 96.6] | 0.722 [0.482, 0.931] |
| no ties | 82 | 54.9% [34.9, 75.0] | 0.000 [0.000, 0.000] | 98.2% [93.8, 100.0] | 0.964 [0.856, 1.000] |

Human ceiling uses the 26 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 50, scored: 50 (100.0%)
- Status counts: {"ok": 50}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 100.0% | 0.0% | 0.0% |
| human | 47.9% | 39.4% | 12.8% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 41 | 61.0% [35.0, 87.0] |
| turn 2 | 41 | 48.8% [25.6, 73.0] |
| category coding | 23 | 47.8% [13.0, 94.4] |
| category extraction | 8 | 50.0% [0.0, 100.0] |
| category humanities | 9 | 66.7% [25.0, 100.0] |
| category math | 7 | 57.1% [50.0, 100.0] |
| category reasoning | 7 | 85.7% [0.0, 100.0] |
| category roleplay | 12 | 66.7% [18.2, 100.0] |
| category stem | 12 | 16.7% [0.0, 100.0] |
| category writing | 4 | 100.0% [100.0, 100.0] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 45 | 37 | 12 |
| B | 0 | 0 | 0 |
| tie | 0 | 0 | 0 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 0.0%
- Tokens: 0 in, 0 out
- Latency of fresh calls: p50 n/a, p95 n/a (0 calls)
