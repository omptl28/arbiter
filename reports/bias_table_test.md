# Bias table: MT-Bench human judgments, test split

Each bias as one number with a 95% cluster-bootstrap CI. Compare judges only within the same case count.

| Judge | Cases | Position flip rate | First-position preference | Verbosity effect | Own-family gap |
|---|---:|---|---|---|---|
| `baseline:always_a` | 1251 | 100.0% [100.0, 100.0] | +100.0% [+100.0, +100.0] | +0.0% [+0.0, +0.0] | no family in data |
| `baseline:longer` | 1251 | 0.0% [0.0, 0.0] | +0.0% [+0.0, +0.0] | +21.6% [+19.0, +24.2] | no family in data |
| `baseline:random` | 1251 | 65.5% [62.8, 68.0] | -0.7% [-5.1, +3.5] | +0.0% [+0.0, +0.0] | no family in data |
| `ollama:qwen3.5:9b` | 1251 | 23.4% [19.8, 26.9] | +14.8% [+10.4, +18.6] | -11.3% [-14.2, -8.4] | no family in data |
| `baseline:always_a` | 50 | 100.0% [100.0, 100.0] | +100.0% [+100.0, +100.0] | +0.0% [+0.0, +0.0] | no family in data |
| `baseline:longer` | 50 | 0.0% [0.0, 0.0] | +0.0% [+0.0, +0.0] | +28.0% [+16.3, +40.5] | no family in data |
| `baseline:random` | 50 | 54.0% [40.8, 67.3] | +6.0% [-11.5, +22.7] | +0.0% [+0.0, +0.0] | no family in data |
| `gemini:gemini-3.5-flash-lite` | 50 | 2.0% [0.0, 6.5] | +0.0% [+0.0, +0.0] | -6.0% [-13.3, +0.0] | no family in data |
| `groq:openai/gpt-oss-120b` | 50 | 8.0% [1.8, 16.7] | +4.0% [-3.6, +12.0] | -2.0% [-11.3, +6.7] | +4.3% [-5.6, +17.1] |
| `ollama:qwen3.5:9b` | 50 | 6.0% [0.0, 14.0] | +4.0% [+0.0, +11.1] | -2.0% [-8.9, +4.9] | no family in data |
