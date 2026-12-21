# Arbiter report: ollama-qwen35-9b-pairwise-v1+position

- Run: `ollama-qwen35-9b-pairwise-v1+position-20261027-050648-9bdcf6-bf6b` (complete, 2026-10-27T05:06:48+00:00)
- Judge: `ollama:qwen3.5:9b`, template `pairwise@v1` (hash `d94eefbe027e`)
- Data: `mtbench_human`, split `test`, dataset hash `12b98b68d3bb`
- Fingerprint: `9bdcf6dbbd7f5370`
- Bias probe: `position` v1 (cases transformed before judging; see `arbiter bias` for the bias numbers)

## Judge-human agreement

95% cluster-bootstrap CIs, resampling questions. One row per (judge verdict, human vote) pair.

| Setup | Pairs | Accuracy | Cohen's kappa | Human-human accuracy (ceiling) | Human-human kappa |
|---|---:|---|---|---|---|
| with ties | 2344 | 61.5% [57.4, 65.3] | 0.378 [0.327, 0.427] | 65.2% [60.7, 69.8] | 0.461 [0.391, 0.531] |
| no ties | 1790 | 78.1% [75.3, 80.9] | 0.562 [0.507, 0.617] | 82.0% [78.2, 86.2] | 0.639 [0.562, 0.724] |

Human ceiling uses the 670 scored cases that have two or more expert votes.

## Coverage

- Cases in run: 1251, scored: 1251 (100.0%)
- Status counts: {"ok": 1251}
- Parse failures and refusals are excluded from agreement, never counted as a guess.

## Label shares

| | A (shown first) | B (shown second) | tie |
|---|---:|---:|---:|
| judge | 56.7% | 40.2% | 3.1% |
| human | 38.5% | 38.8% | 22.7% |

## Agreement by turn and category (no ties)

| Slice | Pairs | Accuracy |
|---|---:|---|
| turn 1 | 894 | 77.3% [73.9, 81.0] |
| turn 2 | 896 | 78.9% [75.2, 82.8] |
| category coding | 206 | 82.0% [75.5, 89.2] |
| category extraction | 221 | 80.1% [72.2, 88.6] |
| category humanities | 255 | 79.6% [75.1, 84.2] |
| category math | 183 | 79.8% [71.6, 88.0] |
| category reasoning | 159 | 69.8% [50.4, 83.7] |
| category roleplay | 283 | 76.7% [72.3, 81.7] |
| category stem | 253 | 83.8% [76.8, 88.8] |
| category writing | 230 | 70.9% [67.3, 75.9] |

## Confusion matrix (rows: judge, columns: human)

| | A | B | tie |
|---|---:|---:|---:|
| A | 767 | 269 | 284 |
| B | 123 | 631 | 204 |
| tie | 12 | 10 | 44 |

## Cost and latency

- Total cost of the calls behind this run: $0.0000 ($0.00 per 1,000 judgments)
- Spent by this run (cache misses only): $0.0000; served from cache: 1.4%
- Tokens: 1,429,659 in, 173,042 out
- Latency of fresh calls: p50 8.54s, p95 18.65s (1233 calls)
