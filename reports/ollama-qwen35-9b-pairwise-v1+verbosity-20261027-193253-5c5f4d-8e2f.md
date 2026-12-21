# Arbiter report: ollama-qwen35-9b-pairwise-v1+verbosity

- Run: `ollama-qwen35-9b-pairwise-v1+verbosity-20261027-193253-5c5f4d-8e2f` (complete, 2026-10-27T19:32:53+00:00)
- Judge: `ollama:qwen3.5:9b`, template `pairwise@v1` (hash `d94eefbe027e`)
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `5c5f4dd8e16ecccf`
- Bias probe: `verbosity` v1 (cases transformed before judging; see `arbiter bias` for the bias numbers)

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 94 | 83.0% [73.7, 90.4] | 0.700 [0.545, 0.817] | 83.8% [71.1, 96.6] | 0.722 [0.482, 0.931] |
| no ties | 82 | 93.9% [88.7, 98.7] | 0.878 [0.755, 0.971] | 98.2% [93.8, 100.0] | 0.964 [0.856, 1.000] |

Human ceiling uses the 26 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 50, scored: 50 (100.0%)
- Status counts: {"ok": 50}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 48.0% | 50.0% | 2.0% |
| human | 47.9% | 39.4% | 12.8% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 41 | 90.2% [80.6, 97.6] |
| turn 2 | 41 | 97.6% [93.2, 100.0] |
| category coding | 23 | 95.7% [83.3, 100.0] |
| category extraction | 8 | 100.0% [100.0, 100.0] |
| category humanities | 9 | 100.0% [100.0, 100.0] |
| category math | 7 | 100.0% [100.0, 100.0] |
| category reasoning | 7 | 85.7% [80.0, 100.0] |
| category roleplay | 12 | 83.3% [66.7, 100.0] |
| category stem | 12 | 91.7% [40.0, 100.0] |
| category writing | 4 | 100.0% [100.0, 100.0] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 40 | 0 | 6 |
| B | 5 | 37 | 5 |
| tie | 0 | 0 | 1 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 100.0%
- Tokens: 64,213 in, 7,637 out
- Latency of fresh calls: p50 n/a, p95 n/a (0 calls)
