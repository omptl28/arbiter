# Arbiter report: groq-gptoss120b-pairwise-v1

- Run: `groq-gptoss120b-pairwise-v1-20261027-044813-11db3d-ad11` (complete, 2026-10-27T04:48:13+00:00)
- Judge: `groq:openai/gpt-oss-120b`, template `pairwise@v1` (hash `d94eefbe027e`)
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `11db3dffce937a85`

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 94 | 78.7% [67.2, 87.7] | 0.629 [0.429, 0.773] | 83.8% [71.1, 96.6] | 0.722 [0.482, 0.931] |
| no ties | 81 | 88.9% [78.5, 96.3] | 0.777 [0.530, 0.923] | 98.2% [93.8, 100.0] | 0.964 [0.856, 1.000] |

Human ceiling uses the 26 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 50, scored: 50 (100.0%)
- Status counts: {"ok": 50}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 46.0% | 50.0% | 4.0% |
| human | 47.9% | 39.4% | 12.8% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 41 | 92.7% [83.8, 100.0] |
| turn 2 | 40 | 85.0% [66.7, 97.5] |
| category coding | 23 | 95.7% [83.3, 100.0] |
| category extraction | 8 | 100.0% [100.0, 100.0] |
| category humanities | 9 | 100.0% [100.0, 100.0] |
| category math | 6 | 83.3% [0.0, 100.0] |
| category reasoning | 7 | 85.7% [0.0, 100.0] |
| category roleplay | 12 | 58.3% [10.0, 85.7] |
| category stem | 12 | 100.0% [100.0, 100.0] |
| category writing | 4 | 75.0% [75.0, 75.0] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 39 | 3 | 4 |
| B | 6 | 33 | 6 |
| tie | 0 | 1 | 2 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 10.0%
- Tokens: 52,946 in, 8,154 out
- Latency of fresh calls: p50 0.81s, p95 1.37s (45 calls)
