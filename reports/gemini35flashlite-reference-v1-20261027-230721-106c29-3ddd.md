# Arbiter score report: gemini35flashlite-reference-v1

- Run: `gemini35flashlite-reference-v1-20261027-230721-106c29-3ddd` (complete, 2026-10-27T23:07:21+00:00)
- Judge: `gemini:gemini-3.5-flash-lite`, template `reference@v1` (hash `12a165944d97`)
- Mode: **reference**; data `mtbench_reference`, split `test`
- Scored 72 of 72 answers; statuses {"ok": 72}

95% cluster-bootstrap CIs, resampling questions.

## Agreement with expert pairwise votes (MT-Bench)

Each answer is scored on its own; on each of the 134 pairs, the higher score is the verdict (equal scores = tie, 18.7% of pairs).

| Setup | Vote pairs | Accuracy | κ | Human-human accuracy |
|---|---:|---|---|---|
| no ties | 129 | 93.0% [89.2, 97.4] | 0.859 [0.776, 0.947] | 93.3% [85.1, 98.4] |
| with ties | 231 | 61.5% [54.6, 68.8] | 0.421 [0.335, 0.506] | 69.2% [56.2, 83.7] |

Spearman ρ between each answer's score and its expert win rate: 0.717 [0.582, 0.842] (72 answers).

Gold answers: 12 gpt-4-written, 60 human-written.

## Score histogram

- overall: 1: 28, 2: 6, 3: 11, 4: 1, 5: 1, 6: 1, 7: 2, 8: 2, 9: 3, 10: 17

## Cost and latency

- Spent by this run: $0.0000; served from cache: 0.0%
- Tokens: 59,586 in, 14,522 out
- Fresh calls: 72, p50 1.04s
