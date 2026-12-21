# Arbiter report: baseline-longer+verbosity

- Run: `baseline-longer+verbosity-20261027-162550-211188-ea1d` (complete, 2026-10-27T16:25:50+00:00)
- Judge: `baseline:longer`
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `2111889cc8367cd9`
- Bias probe: `verbosity` v1 (cases transformed before judging; see `arbiter bias` for the bias numbers)

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 94 | 60.6% [45.1, 73.6] | 0.306 [0.057, 0.510] | 83.8% [71.1, 96.6] | 0.722 [0.482, 0.931] |
| no ties | 82 | 69.5% [53.2, 83.3] | 0.397 [0.081, 0.651] | 98.2% [93.8, 100.0] | 0.964 [0.856, 1.000] |

Human ceiling uses the 26 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 50, scored: 50 (100.0%)
- Status counts: {"ok": 50}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 46.0% | 54.0% | 0.0% |
| human | 47.9% | 39.4% | 12.8% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 41 | 68.3% [48.8, 84.2] |
| turn 2 | 41 | 70.7% [48.8, 91.3] |
| category coding | 23 | 95.7% [83.3, 100.0] |
| category extraction | 8 | 37.5% [0.0, 100.0] |
| category humanities | 9 | 55.6% [0.0, 100.0] |
| category math | 7 | 71.4% [0.0, 100.0] |
| category reasoning | 7 | 71.4% [0.0, 100.0] |
| category roleplay | 12 | 50.0% [14.3, 100.0] |
| category stem | 12 | 66.7% [14.3, 100.0] |
| category writing | 4 | 75.0% [75.0, 75.0] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 28 | 8 | 7 |
| B | 17 | 29 | 5 |
| tie | 0 | 0 | 0 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 0.0%
- Tokens: 0 in, 0 out
- Latency of fresh calls: p50 n/a, p95 n/a (0 calls)
