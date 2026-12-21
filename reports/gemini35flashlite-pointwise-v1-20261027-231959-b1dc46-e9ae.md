# Arbiter score report: gemini35flashlite-pointwise-v1

- Run: `gemini35flashlite-pointwise-v1-20261027-231959-b1dc46-e9ae` (complete, 2026-10-27T23:19:59+00:00)
- Judge: `gemini:gemini-3.5-flash-lite`, template `pointwise@v1` (hash `b88e86a7f7a4`)
- Mode: **pointwise**; data `helpsteer2`, split `test`
- Scored 60 of 60 answers; statuses {"ok": 60}

95% cluster-bootstrap CIs, resampling prompts.

## Agreement with human ratings (HelpSteer2, 0-4)

| Criterion | Answers | Spearman ρ | Kendall τ-b | Pearson r | QWK | Exact | Within 1 | Judge mean | Human mean |
|---|---:|---|---|---|---|---|---|---:|---:|
| helpfulness | 60 | 0.431 [0.188, 0.627] | 0.378 [0.167, 0.560] | 0.639 [0.438, 0.787] | 0.636 [0.424, 0.780] | 40.0% [30.0, 50.0] | 86.7% [78.3, 95.0] | 2.95 | 2.88 |
| correctness | 60 | 0.523 [0.290, 0.697] | 0.462 [0.253, 0.629] | 0.676 [0.484, 0.832] | 0.670 [0.448, 0.823] | 46.7% [35.0, 58.3] | 86.7% [76.7, 95.0] | 3.00 | 3.02 |
| coherence | 60 | 0.612 [0.282, 0.853] | 0.593 [0.276, 0.811] | 0.720 [0.284, 0.891] | 0.718 [0.244, 0.881] | 75.0% [61.7, 85.0] | 95.0% [86.7, 100.0] | 3.57 | 3.60 |
| complexity | 60 | 0.154 [-0.130, 0.406] | 0.148 [-0.117, 0.381] | 0.173 [-0.071, 0.392] | 0.167 [-0.063, 0.379] | 45.0% [30.0, 60.0] | 96.7% [91.7, 100.0] | 1.42 | 1.58 |
| verbosity | 60 | 0.496 [0.275, 0.661] | 0.463 [0.261, 0.623] | 0.556 [0.324, 0.725] | 0.432 [0.202, 0.631] | 58.3% [45.0, 71.7] | 90.0% [80.0, 100.0] | 2.18 | 1.97 |

## Within-prompt pairs

Each prompt has two responses. Where people rated them differently, does the judge's score order them the same way?

| Criterion | Pairs | Judge tie share | Accuracy, judge ties dropped | Accuracy, a tie counts half |
|---|---:|---:|---|---|
| helpfulness | 21 | 52.4% | 80.0% [50.0, 100.0] | 64.3% [52.4, 76.2] |
| correctness | 20 | 55.0% | 100.0% [100.0, 100.0] | 72.5% [62.5, 85.0] |

## Score histogram

- coherence: 1: 4, 2: 3, 3: 8, 4: 45
- complexity: 0: 3, 1: 32, 2: 22, 3: 3
- correctness: 0: 8, 1: 3, 2: 6, 3: 7, 4: 36
- helpfulness: 0: 6, 1: 7, 2: 5, 3: 8, 4: 34
- verbosity: 1: 1, 2: 49, 3: 8, 4: 2

## Cost and latency

- Spent by this run: $0.0000; served from cache: 0.0%
- Tokens: 51,724 in, 12,154 out
- Fresh calls: 60, p50 2.02s
