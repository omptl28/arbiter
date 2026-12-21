# Arbiter score report: baseline-longer

- Run: `baseline-longer-20261027-225948-afdfaf-572b` (complete, 2026-10-27T22:59:48+00:00)
- Judge: `baseline:longer`
- Mode: **pointwise**; data `helpsteer2`, split `test`
- Scored 816 of 816 answers; statuses {"ok": 816}

95% cluster-bootstrap CIs, resampling prompts.

## Agreement with human ratings (HelpSteer2, 0-4)

| Criterion | Answers | Spearman ρ | Kendall τ-b | Pearson r | QWK | Exact | Within 1 | Judge mean | Human mean |
|---|---:|---|---|---|---|---|---|---:|---:|
| helpfulness | 816 | 0.136 [0.062, 0.206] | 0.104 [0.047, 0.155] | 0.158 [0.089, 0.221] | n/a | n/a | n/a | 1467.10 | 2.90 |
| correctness | 816 | 0.152 [0.078, 0.219] | 0.116 [0.059, 0.168] | 0.183 [0.119, 0.243] | n/a | n/a | n/a | 1467.10 | 3.00 |
| coherence | 816 | -0.019 [-0.093, 0.057] | -0.016 [-0.076, 0.041] | 0.001 [-0.083, 0.079] | n/a | n/a | n/a | 1467.10 | 3.66 |
| complexity | 816 | 0.393 [0.325, 0.462] | 0.312 [0.257, 0.365] | 0.362 [0.304, 0.422] | n/a | n/a | n/a | 1467.10 | 1.66 |
| verbosity | 816 | 0.588 [0.539, 0.642] | 0.473 [0.428, 0.519] | 0.537 [0.491, 0.586] | n/a | n/a | n/a | 1467.10 | 1.93 |

This judge doesn't score on the 0-4 scale, so only the rank measures apply.

## Within-prompt pairs

Each prompt has two responses. Where people rated them differently, does the judge's score order them the same way?

| Criterion | Pairs | Judge tie share | Accuracy, judge ties dropped | Accuracy, a tie counts half |
|---|---:|---:|---|---|
| helpfulness | 297 | 0.0% | 60.6% [55.2, 66.0] | 60.6% [55.2, 66.0] |
| correctness | 285 | 0.0% | 58.9% [53.3, 64.6] | 58.9% [53.3, 64.6] |

## Score histogram


## Cost and latency

- Spent by this run: $0.0000; served from cache: 0.0%
- Tokens: 0 in, 0 out
- Fresh calls: 0, p50 n/a
