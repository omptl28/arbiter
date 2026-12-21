# Arbiter report: groq-gptoss120b-pairwise-v1

- Run: `groq-gptoss120b-pairwise-v1-20261027-014909-799bfe-c2a2` (complete, 2026-10-27T01:49:09+00:00)
- Judge: `groq:openai/gpt-oss-120b`, template `pairwise@v1` (hash `d94eefbe027e`)
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `799bfe5b7a244169`

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 10 | 50.0% [18.2, 100.0] | -0.136 [-0.226, 0.000] | 71.4% [33.3, 100.0] | 0.300 [-0.500, 0.357] |
| no ties | 8 | 62.5% [18.2, 100.0] | 0.000 [0.000, 0.000] | 100.0% [100.0, 100.0] | n/a |

Human ceiling uses the 3 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 5, scored: 5 (100.0%)
- Status counts: {"ok": 5}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 20.0% | 80.0% | 0.0% |
| human | 0.0% | 80.0% | 20.0% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 3 | 100.0% [100.0, 100.0] |
| turn 2 | 5 | 40.0% [0.0, 100.0] |
| category coding | 4 | 100.0% [100.0, 100.0] |
| category reasoning | 1 | 100.0% [100.0, 100.0] |
| category roleplay | 3 | 0.0% [0.0, 0.0] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 0 | 3 | 0 |
| B | 0 | 5 | 2 |
| tie | 0 | 0 | 0 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 0.0%
- Tokens: 4,637 in, 1,102 out
- Latency of fresh calls: p50 0.78s, p95 1.25s (5 calls)
