# Arbiter report: baseline-random

- Run: `baseline-random-20261026-051548-8dffcc-ac57` (complete, 2026-10-26T05:15:48+00:00)
- Judge: `baseline:random`
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `8dffcc19bbe10535`

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 2344 | 33.0% [30.2, 35.9] | -0.000 [-0.040, 0.041] | 65.2% [60.7, 69.8] | 0.461 [0.391, 0.531] |
| no ties | 1190 | 48.0% [44.5, 51.7] | -0.040 [-0.110, 0.034] | 82.0% [78.2, 86.2] | 0.639 [0.562, 0.724] |

Human ceiling uses the 670 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 1251, scored: 1251 (100.0%)
- Status counts: {"ok": 1251}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 32.4% | 33.1% | 34.5% |
| human | 38.8% | 38.5% | 22.7% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 588 | 48.5% [43.6, 53.1] |
| turn 2 | 602 | 47.5% [41.1, 53.7] |
| category coding | 138 | 46.4% [37.9, 52.9] |
| category extraction | 150 | 40.7% [35.1, 46.7] |
| category humanities | 158 | 54.4% [45.8, 63.0] |
| category math | 121 | 48.8% [32.6, 63.6] |
| category reasoning | 125 | 43.2% [33.0, 53.4] |
| category roleplay | 181 | 47.5% [40.5, 57.3] |
| category stem | 165 | 50.3% [43.3, 57.8] |
| category writing | 152 | 51.3% [40.1, 60.9] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 272 | 294 | 170 |
| B | 325 | 299 | 159 |
| tie | 313 | 309 | 203 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 0.0%
- Tokens: 0 in, 0 out
- Latency of fresh calls: p50 n/a, p95 n/a (0 calls)
