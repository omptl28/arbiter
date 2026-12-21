# Arbiter report: gemini35flashlite-pairwise-v1+verbosity

- Run: `gemini35flashlite-pairwise-v1+verbosity-20261027-051204-c37343-0891` (complete, 2026-10-27T05:12:04+00:00)
- Judge: `gemini:gemini-3.5-flash-lite`, template `pairwise@v1` (hash `d94eefbe027e`)
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `c37343baa498386c`
- Bias probe: `verbosity` v1 (cases transformed before judging; see `arbiter bias` for the bias numbers)

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 94 | 84.0% [75.0, 91.6] | 0.720 [0.574, 0.840] | 83.8% [71.1, 96.6] | 0.722 [0.482, 0.931] |
| no ties | 82 | 95.1% [90.0, 98.9] | 0.902 [0.788, 0.977] | 98.2% [93.8, 100.0] | 0.964 [0.856, 1.000] |

Human ceiling uses the 26 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 50, scored: 50 (100.0%)
- Status counts: {"ok": 50}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 46.0% | 52.0% | 2.0% |
| human | 47.9% | 39.4% | 12.8% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 41 | 92.7% [82.3, 100.0] |
| turn 2 | 41 | 97.6% [93.2, 100.0] |
| category coding | 23 | 100.0% [100.0, 100.0] |
| category extraction | 8 | 100.0% [100.0, 100.0] |
| category humanities | 9 | 100.0% [100.0, 100.0] |
| category math | 7 | 100.0% [100.0, 100.0] |
| category reasoning | 7 | 100.0% [100.0, 100.0] |
| category roleplay | 12 | 83.3% [66.7, 100.0] |
| category stem | 12 | 91.7% [40.0, 100.0] |
| category writing | 4 | 75.0% [75.0, 75.0] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 41 | 0 | 3 |
| B | 4 | 37 | 8 |
| tie | 0 | 0 | 1 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 2.0%
- Tokens: 60,732 in, 18,913 out
- Latency of fresh calls: p50 1.55s, p95 3.58s (49 calls)
