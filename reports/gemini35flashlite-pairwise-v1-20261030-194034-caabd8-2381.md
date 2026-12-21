# Arbiter report: gemini35flashlite-pairwise-v1

- Run: `gemini35flashlite-pairwise-v1-20261030-194034-caabd8-2381` (complete, 2026-10-30T19:40:34+00:00)
- Judge: `gemini:gemini-3.5-flash-lite`, template `pairwise@v1` (hash `d94eefbe027e`)
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `caabd80c77e8220d`

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 1149 | 71.7% [67.7, 75.5] | 0.541 [0.481, 0.597] | 67.1% [61.0, 73.2] | 0.482 [0.387, 0.575] |
| no ties | 895 | 85.4% [82.0, 88.6] | 0.707 [0.640, 0.772] | 82.0% [76.0, 87.5] | 0.639 [0.520, 0.750] |

Human ceiling uses the 332 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 600, scored: 600 (100.0%)
- Status counts: {"ok": 600}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 46.3% | 46.0% | 7.7% |
| human | 40.9% | 38.5% | 20.6% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 458 | 84.3% [79.6, 89.1] |
| turn 2 | 437 | 86.5% [82.9, 89.9] |
| category coding | 116 | 91.4% [89.8, 93.6] |
| category extraction | 125 | 86.4% [77.1, 95.7] |
| category humanities | 115 | 83.5% [78.0, 88.7] |
| category math | 98 | 93.9% [85.5, 99.2] |
| category reasoning | 76 | 92.1% [83.9, 97.9] |
| category roleplay | 144 | 86.8% [80.3, 93.3] |
| category stem | 107 | 80.4% [68.1, 89.7] |
| category writing | 114 | 71.1% [61.3, 78.0] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 382 | 54 | 97 |
| B | 77 | 382 | 80 |
| tie | 11 | 6 | 60 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 30.0%
- Tokens: 652,468 in, 246,367 out
- Latency of fresh calls: p50 1.62s, p95 4.87s (420 calls)
