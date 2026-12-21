# Arbiter score report: ollama-qwen35-9b-reference-v1

- Run: `ollama-qwen35-9b-reference-v1-20261027-223624-c7b5cf-1ecb` (complete, 2026-10-27T22:36:24+00:00)
- Judge: `ollama:qwen3.5:9b`, template `reference@v1` (hash `12a165944d97`)
- Mode: **reference**; data `mtbench_reference`, split `test`
- Scored 252 of 252 answers; statuses {"ok": 252}

95% cluster-bootstrap CIs, resampling questions.

## Agreement with expert pairwise votes (MT-Bench)

Each answer is scored on its own; on each of the 464 pairs, the higher score is the verdict (equal scores = tie, 36.4% of pairs).

| Setup | Vote pairs | Accuracy | κ | Human-human accuracy |
|---|---:|---|---|---|
| no ties | 432 | 92.6% [89.0, 95.7] | 0.851 [0.779, 0.914] | 93.5% [88.4, 96.9] |
| with ties | 859 | 68.5% [63.2, 73.2] | 0.526 [0.447, 0.597] | 73.3% [66.5, 79.9] |

Spearman ρ between each answer's score and its expert win rate: 0.664 [0.598, 0.725] (252 answers).

Gold answers: 24 gpt-4-written, 228 human-written.

## Score histogram

- overall: 1: 52, 2: 112, 3: 5, 4: 2, 5: 6, 6: 4, 7: 3, 8: 1, 9: 7, 10: 60

## Cost and latency

- Spent by this run: $0.0000; served from cache: 0.4%
- Tokens: 182,737 in, 26,489 out
- Fresh calls: 251, p50 6.27s
