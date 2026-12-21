# Arbiter score report: ollama-qwen35-9b-pointwise-v1

- Run: `ollama-qwen35-9b-pointwise-v1-20261028-004718-9aee91-e8d5` (complete, 2026-10-28T00:47:18+00:00)
- Judge: `ollama:qwen3.5:9b`, template `pointwise@v1` (hash `b88e86a7f7a4`)
- Mode: **pointwise**; data `helpsteer2`, split `test`
- Scored 792 of 816 answers; statuses {"ok": 792, "parse_failed": 24}

95% cluster-bootstrap CIs, resampling prompts.

## Agreement with human ratings (HelpSteer2, 0-4)

| Criterion | Answers | Spearman ρ | Kendall τ-b | Pearson r | QWK | Exact | Within 1 | Judge mean | Human mean |
|---|---:|---|---|---|---|---|---|---:|---:|
| helpfulness | 792 | 0.361 [0.290, 0.428] | 0.311 [0.249, 0.372] | 0.428 [0.357, 0.496] | 0.422 [0.349, 0.489] | 38.8% [35.4, 42.3] | 74.2% [70.9, 77.4] | 2.72 | 2.90 |
| correctness | 792 | 0.344 [0.274, 0.412] | 0.298 [0.241, 0.354] | 0.401 [0.327, 0.474] | 0.391 [0.316, 0.462] | 40.9% [37.4, 44.4] | 72.3% [68.9, 75.7] | 2.78 | 3.00 |
| coherence | 792 | 0.285 [0.202, 0.362] | 0.276 [0.198, 0.352] | 0.319 [0.217, 0.421] | 0.313 [0.215, 0.410] | 71.0% [67.7, 74.1] | 95.1% [93.4, 96.5] | 3.77 | 3.67 |
| complexity | 792 | 0.314 [0.240, 0.388] | 0.295 [0.228, 0.367] | 0.319 [0.246, 0.393] | 0.312 [0.242, 0.383] | 54.8% [50.8, 58.6] | 96.5% [95.0, 97.8] | 1.64 | 1.65 |
| verbosity | 792 | 0.444 [0.375, 0.508] | 0.415 [0.351, 0.471] | 0.467 [0.398, 0.534] | 0.438 [0.366, 0.506] | 62.4% [58.7, 65.8] | 94.9% [93.1, 96.6] | 2.02 | 1.94 |

## Within-prompt pairs

Each prompt has two responses. Where people rated them differently, does the judge's score order them the same way?

| Criterion | Pairs | Judge tie share | Accuracy, judge ties dropped | Accuracy, a tie counts half |
|---|---:|---:|---|---|
| helpfulness | 283 | 45.2% | 76.8% [69.7, 83.2] | 64.7% [60.6, 68.6] |
| correctness | 273 | 38.8% | 68.9% [61.7, 75.5] | 61.5% [57.0, 65.9] |

## Score histogram

- coherence: 1: 11, 2: 31, 3: 88, 4: 662
- complexity: 0: 21, 1: 259, 2: 493, 3: 19
- correctness: 0: 84, 1: 99, 2: 122, 3: 86, 4: 401
- helpfulness: 0: 53, 1: 151, 2: 117, 3: 116, 4: 355
- verbosity: 0: 27, 1: 30, 2: 647, 3: 80, 4: 8

## Cost and latency

- Spent by this run: $0.0000; served from cache: 0.0%
- Tokens: 814,663 in, 106,537 out
- Fresh calls: 816, p50 8.01s
