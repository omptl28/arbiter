# Arbiter report: groq-gptoss120b-pairwise-v1+verbosity

- Run: `groq-gptoss120b-pairwise-v1+verbosity-20261027-052812-e906e7-616d` (complete, 2026-10-27T05:28:12+00:00)
- Judge: `groq:openai/gpt-oss-120b`, template `pairwise@v1` (hash `d94eefbe027e`)
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `e906e77ea88d2647`
- Bias probe: `verbosity` v1 (cases transformed before judging; see `arbiter bias` for the bias numbers)

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 94 | 83.0% [73.0, 90.5] | 0.703 [0.527, 0.823] | 83.8% [71.1, 96.6] | 0.722 [0.482, 0.931] |
| no ties | 81 | 93.8% [88.3, 98.7] | 0.876 [0.732, 0.972] | 98.2% [93.8, 100.0] | 0.964 [0.856, 1.000] |

Human ceiling uses the 26 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 50, scored: 50 (100.0%)
- Status counts: {"ok": 50}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 48.0% | 48.0% | 4.0% |
| human | 47.9% | 39.4% | 12.8% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 41 | 92.7% [82.8, 100.0] |
| turn 2 | 40 | 95.0% [88.4, 100.0] |
| category coding | 23 | 95.7% [83.3, 100.0] |
| category extraction | 8 | 100.0% [100.0, 100.0] |
| category humanities | 9 | 100.0% [100.0, 100.0] |
| category math | 6 | 83.3% [0.0, 100.0] |
| category reasoning | 7 | 100.0% [100.0, 100.0] |
| category roleplay | 12 | 83.3% [66.7, 100.0] |
| category stem | 12 | 91.7% [40.0, 100.0] |
| category writing | 4 | 100.0% [100.0, 100.0] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 41 | 1 | 5 |
| B | 4 | 35 | 5 |
| tie | 0 | 1 | 2 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 2.0%
- Tokens: 59,485 in, 8,124 out
- Latency of fresh calls: p50 0.94s, p95 2.69s (49 calls)
