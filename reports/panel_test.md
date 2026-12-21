# Judge panel vs best single judge: MT-Bench expert votes, test split

Members: `gemini:gemini-3.5-flash-lite`, `groq:openai/gpt-oss-120b`, `ollama:qwen3.5:9b`. Every row is scored on the same **320 cases** (every member gave a valid verdict) and the same expert votes. 95% cluster-bootstrap CIs, resampling questions.

- **With ties:** share of all expert votes the verdict matches (tie = tie).
- **Expert-decided:** share of the votes where the expert picked a side; a judge tie counts as a miss.
- **List price:** what the same tokens would cost per 1,000 judgments at the providers' paid rates. Nothing was charged: every run was free (recorded spend $0).
- **Latency:** per case, the slowest member (panel members are called in parallel), fresh calls only.

| Judge or panel | With ties | Expert-decided | κ (with ties) | Judge ties | Calls per case | List price / 1k | p50 / p95 latency |
|---|---|---|---|---:|---:|---:|---|
| **Gemini** | 73.0% [67.9, 77.4] | 86.0% [81.8, 89.6] | 0.557 [0.483, 0.622] | 6.9% | 1 | $1.33 | 2.9 s / 34.6 s |
| Groq | 69.4% [63.8, 74.5] | 83.8% [79.1, 88.5] | 0.492 [0.413, 0.566] | 3.1% | 1 | $0.259 | 0.8 s / 1.8 s |
| Qwen | 69.7% [64.3, 74.7] | 84.6% [79.9, 88.7] | 0.498 [0.424, 0.570] | 3.8% | 1 | $0 | 9.1 s / 20.1 s |
| Gemini + Groq + Qwen | 72.0% [66.8, 76.6] | 86.4% [82.3, 89.9] | 0.538 [0.465, 0.605] | 5.0% | 3 | $1.59 | 13.7 s / 39.1 s |
| Gemini + Groq | 70.2% [64.4, 75.5] | 78.9% [72.8, 84.6] | 0.529 [0.446, 0.606] | 17.5% | 2 | $1.59 | 2.9 s / 34.6 s |
| Gemini + Qwen | 71.2% [65.4, 76.3] | 79.3% [73.1, 84.8] | 0.546 [0.464, 0.618] | 19.1% | 2 | $1.33 | 13.7 s / 39.1 s |
| Groq + Qwen | 67.8% [61.6, 73.8] | 75.5% [67.8, 82.2] | 0.497 [0.410, 0.580] | 21.6% | 2 | $0.259 | 9.1 s / 20.1 s |
| Gemini + Groq + Qwen (confidence-weighted) | 71.7% [66.2, 76.3] | 86.4% [82.3, 89.9] | 0.532 [0.456, 0.599] | 4.7% | 3 | $1.59 | 13.7 s / 39.1 s |

### Each panel minus the best single judge (**Gemini**, chosen on these same cases)

| Panel | With ties | Expert-decided |
|---|---|---|
| Groq | -3.6 [-6.5, -0.8] | -2.2 [-5.6, +1.1] |
| Qwen | -3.3 [-6.4, -0.5] | -1.4 [-4.8, +1.8] |
| Gemini + Groq + Qwen | -1.0 [-2.4, +0.2] | +0.4 [-1.1, +2.0] |
| Gemini + Groq | -2.8 [-6.1, +0.2] | -7.1 [-11.3, -3.5] |
| Gemini + Qwen | -1.8 [-5.5, +1.6] | -6.7 [-10.8, -3.5] |
| Groq + Qwen | -5.2 [-10.1, -0.7] | -10.5 [-16.3, -5.4] |
| Gemini + Groq + Qwen (confidence-weighted) | -1.3 [-3.0, +0.2] | +0.4 [-1.1, +2.0] |

### When the three judges agree

All three gave the same verdict on 74.7% of cases (239). Those verdicts match 80.4% [75.2, 84.7] of expert votes (with ties); the rest 46.8% [38.6, 54.6]. As a confidence signal, the share of judges that agree has AUROC 0.657.

### One judge in both answer orders (from the Week 3 swap probe)

Agree in both orders → that verdict; otherwise tie. Two calls per case.

| Judge | Cases | One order, with ties | Both orders, with ties | Difference, with ties | Difference, expert-decided |
|---|---:|---|---|---|---|
| Gemini | 50 | 85.1% [77.4, 91.6] | 85.1% [77.4, 91.6] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] |
| Groq | 50 | 78.7% [67.2, 87.7] | 78.7% [67.6, 87.3] | +0.0 [-3.2, +3.1] | -1.2 [-4.3, +0.0] |
| Qwen | 1250 | 63.1% [58.9, 66.9] | 62.5% [59.1, 65.9] | -0.6 [-3.1, +2.4] | -10.6 [-13.1, -8.3] |

### Score panel: mean of the judges' rubric scores (HelpSteer2, 60 responses)

Spearman ρ against the human rating; the last column is the mean's ρ minus the best single judge's (paired, resampling prompts).

| Criterion | Gemini | Groq | Qwen | Mean of judges | Mean − best single |
|---|---|---|---|---|---|
| helpfulness | 0.431 | 0.458 | 0.406 | 0.484 | +0.026 [-0.096, +0.116] (vs Groq) |
| correctness | 0.523 | 0.170 | 0.462 | 0.448 | -0.075 [-0.204, +0.036] (vs Gemini) |
| coherence | 0.612 | 0.507 | 0.491 | 0.585 | -0.027 [-0.183, +0.164] (vs Gemini) |
| complexity | 0.154 | 0.163 | 0.134 | 0.218 | +0.055 [-0.172, +0.264] (vs Groq) |
| verbosity | 0.496 | 0.677 | 0.463 | 0.671 | -0.006 [-0.080, +0.066] (vs Groq) |

### Score panel on MT-Bench (reference-based 1-10): mean score per answer, 72 answers, 134 pairs

| Qwen | Gemini | Groq | Mean of judges | Mean − best single |
|---|---|---|---|---|
| 66.7% [57.2, 74.0] | 61.5% [54.6, 68.8] | 71.0% [61.8, 78.3] | 64.5% [56.5, 72.4] | -6.5 [-18.4, +6.7] (vs Groq) |

### Score panel on MT-Bench (single answer 1-10): mean score per answer, 72 answers, 134 pairs

| Gemini | Groq | Qwen | Mean of judges | Mean − best single |
|---|---|---|---|---|
| 65.8% [60.5, 71.4] | 59.3% [50.8, 67.9] | 49.4% [42.5, 57.7] | 61.0% [53.1, 68.5] | -4.8 [-8.9, -1.7] (vs Gemini) |

### Cost accounting: every judge call in the store

List prices as of 2026-10-29: `gemini:gemini-3.5-flash-lite` $0.30 in / $2.50 out per million tokens (ai.google.dev/gemini-api/docs/pricing (Standard paid tier; page updated 2026-10-28)); `groq:openai/gpt-oss-120b` $0.15 in / $0.60 out per million tokens (Groq on-demand rate as listed by third-party trackers (e.g. morphllm.com/groq-pricing, 2026-10); groq.com/pricing did not render the 120B row). Local judges cost $0 per token.

| Judge | Runs | Fresh calls | Input tokens | Output tokens | Recorded spend | List-price equivalent |
|---|---:|---:|---:|---:|---:|---:|
| `gemini:gemini-3.5-flash-lite` | 37 | 903 | 919,828 | 332,628 | $0.00 | $1.11 |
| `groq:openai/gpt-oss-120b` | 39 | 623 | 598,790 | 97,094 | $0.00 | $0.148 |
| `ollama:qwen3.5:9b` | 29 | 5,478 | 5,824,745 | 699,636 | $0.00 | $0 |
