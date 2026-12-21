# Arbiter report: ollama-qwen35-9b-pairwise-v1+verbosity

- Run: `ollama-qwen35-9b-pairwise-v1+verbosity-20261027-085533-8aeaef-443d` (complete, 2026-10-27T08:55:33+00:00)
- Judge: `ollama:qwen3.5:9b`, template `pairwise@v1` (hash `d94eefbe027e`)
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `8aeaefc2a1c7e3d9`
- Bias probe: `verbosity` v1 (cases transformed before judging; see `arbiter bias` for the bias numbers)

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 2344 | 60.2% [55.9, 64.1] | 0.354 [0.299, 0.407] | 65.2% [60.7, 69.8] | 0.461 [0.391, 0.531] |
| no ties | 1801 | 77.0% [73.5, 80.4] | 0.540 [0.470, 0.608] | 82.0% [78.2, 86.2] | 0.639 [0.562, 0.724] |

Human ceiling uses the 670 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 1251, scored: 1251 (100.0%)
- Status counts: {"ok": 1251}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 55.1% | 43.4% | 1.5% |
| human | 38.8% | 38.5% | 22.7% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 898 | 75.8% [71.9, 79.9] |
| turn 2 | 903 | 78.2% [74.1, 82.3] |
| category coding | 205 | 83.4% [78.2, 88.8] |
| category extraction | 227 | 78.4% [66.0, 87.3] |
| category humanities | 255 | 75.3% [63.5, 84.7] |
| category math | 188 | 84.0% [73.0, 92.8] |
| category reasoning | 163 | 74.2% [63.4, 82.6] |
| category roleplay | 278 | 77.7% [71.3, 83.7] |
| category stem | 255 | 80.8% [76.7, 83.6] |
| category writing | 230 | 63.0% [56.8, 69.8] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 725 | 236 | 309 |
| B | 178 | 662 | 199 |
| tie | 7 | 4 | 24 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 0.2%
- Tokens: 1,559,109 in, 157,858 out
- Latency of fresh calls: p50 10.93s, p95 22.50s (1248 calls)
