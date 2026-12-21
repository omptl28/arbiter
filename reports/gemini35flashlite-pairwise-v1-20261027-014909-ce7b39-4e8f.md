# Arbiter report: gemini35flashlite-pairwise-v1

- Run: `gemini35flashlite-pairwise-v1-20261027-014909-ce7b39-4e8f` (complete, 2026-10-27T01:49:09+00:00)
- Judge: `gemini:gemini-3.5-flash-lite`, template `pairwise@v1` (hash `d94eefbe027e`)
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `ce7b39cbddae091c`

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 10 | 80.0% [50.0, 100.0] | 0.000 [0.000, 0.000] | 71.4% [33.3, 100.0] | 0.300 [-0.500, 0.357] |
| no ties | 8 | 100.0% [100.0, 100.0] | n/a | 100.0% [100.0, 100.0] | n/a |

Human ceiling uses the 3 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 5, scored: 5 (100.0%)
- Status counts: {"ok": 5}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 0.0% | 100.0% | 0.0% |
| human | 0.0% | 80.0% | 20.0% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 3 | 100.0% [100.0, 100.0] |
| turn 2 | 5 | 100.0% [100.0, 100.0] |
| category coding | 4 | 100.0% [100.0, 100.0] |
| category reasoning | 1 | 100.0% [100.0, 100.0] |
| category roleplay | 3 | 100.0% [100.0, 100.0] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 0 | 0 | 0 |
| B | 0 | 8 | 2 |
| tie | 0 | 0 | 0 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 0.0%
- Tokens: 4,688 in, 2,461 out
- Latency of fresh calls: p50 2.44s, p95 3.16s (5 calls)
