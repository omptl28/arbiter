# Arbiter score report: groq-gptoss120b-pointwise-v1

- Run: `groq-gptoss120b-pointwise-v1-20261027-234253-5e3a0d-99d0` (complete, 2026-10-27T23:42:53+00:00)
- Judge: `groq:openai/gpt-oss-120b`, template `pointwise@v1` (hash `b88e86a7f7a4`)
- Mode: **pointwise**; data `helpsteer2`, split `test`
- Scored 60 of 60 answers; statuses {"ok": 60}

95% cluster-bootstrap CIs, resampling prompts.

## Agreement with human ratings (HelpSteer2, 0-4)

| Criterion | Answers | Spearman ρ | Kendall τ-b | Pearson r | QWK | Exact | Within 1 | Judge mean | Human mean |
|---|---:|---|---|---|---|---|---|---:|---:|
| helpfulness | 60 | 0.458 [0.263, 0.620] | 0.396 [0.233, 0.550] | 0.529 [0.354, 0.668] | 0.467 [0.281, 0.630] | 40.0% [28.3, 53.3] | 70.0% [58.3, 81.7] | 2.22 | 2.88 |
| correctness | 60 | 0.170 [-0.123, 0.441] | 0.149 [-0.100, 0.385] | 0.306 [-0.003, 0.564] | 0.305 [-0.003, 0.547] | 35.0% [21.7, 48.3] | 71.7% [60.0, 83.3] | 2.98 | 3.02 |
| coherence | 60 | 0.507 [0.237, 0.724] | 0.488 [0.234, 0.695] | 0.568 [0.254, 0.799] | 0.545 [0.180, 0.768] | 65.0% [50.0, 78.3] | 93.3% [85.0, 100.0] | 3.37 | 3.60 |
| complexity | 60 | 0.163 [-0.054, 0.369] | 0.154 [-0.073, 0.348] | 0.171 [-0.016, 0.344] | 0.135 [-0.011, 0.292] | 38.3% [26.7, 50.0] | 96.7% [91.7, 100.0] | 1.15 | 1.58 |
| verbosity | 60 | 0.677 [0.489, 0.801] | 0.625 [0.445, 0.742] | 0.726 [0.578, 0.819] | 0.607 [0.435, 0.721] | 45.0% [33.3, 58.3] | 91.7% [85.0, 98.3] | 2.53 | 1.97 |

## Within-prompt pairs

Each prompt has two responses. Where people rated them differently, does the judge's score order them the same way?

| Criterion | Pairs | Judge tie share | Accuracy, judge ties dropped | Accuracy, a tie counts half |
|---|---:|---:|---|---|
| helpfulness | 21 | 42.9% | 83.3% [58.3, 100.0] | 69.0% [54.8, 83.3] |
| correctness | 20 | 60.0% | 50.0% [12.5, 87.5] | 50.0% [35.0, 65.0] |

## Score histogram

- coherence: 1: 3, 2: 4, 3: 21, 4: 32
- complexity: 0: 4, 1: 45, 2: 9, 3: 2
- correctness: 0: 5, 1: 8, 2: 4, 3: 9, 4: 34
- helpfulness: 0: 5, 1: 16, 2: 13, 3: 13, 4: 13
- verbosity: 0: 1, 1: 6, 2: 19, 3: 28, 4: 6

## Cost and latency

- Spent by this run: $0.0000; served from cache: 0.0%
- Tokens: 52,118 in, 9,862 out
- Fresh calls: 60, p50 0.85s
