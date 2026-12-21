# Calibration table: MT-Bench expert votes, test split

Stated confidence against agreement with expert votes, ties included (as the confidence is defined). Compare judges only within the same case count.

| Judge | Cases | Mean confidence | Accuracy | Overconfidence | ECE | Brier | AUROC (confidence) | AUROC (order-consistency) |
|---|---:|---:|---:|---|---|---|---|---|
| `ollama:qwen3.5:9b` | 1251 | 94.5% | 63.1% | +31.4% [+27.5, +35.6] | 0.314 [0.275, 0.356] | 0.322 [0.287, 0.360] | 0.627 [0.579, 0.669] | 0.630 [0.602, 0.653] |
| `gemini:gemini-3.5-flash-lite` | 600 | 92.7% | 71.7% | +21.0% [+17.2, +24.4] | 0.219 [0.186, 0.253] | 0.230 [0.200, 0.259] | 0.707 [0.663, 0.749] | n/a |
| `groq:openai/gpt-oss-120b` | 320 | 93.1% | 69.4% | +23.7% [+19.3, +28.5] | 0.237 [0.193, 0.285] | 0.253 [0.212, 0.295] | 0.749 [0.694, 0.803] | n/a |
| `gemini:gemini-3.5-flash-lite` | 180 | 94.9% | 77.9% | +17.0% [+12.7, +21.2] | 0.170 [0.139, 0.218] | 0.182 [0.147, 0.222] | 0.750 [0.671, 0.822] | n/a |
| `groq:openai/gpt-oss-120b` | 180 | 93.9% | 73.7% | +20.1% [+14.6, +26.4] | 0.201 [0.146, 0.264] | 0.220 [0.169, 0.277] | 0.784 [0.727, 0.828] | n/a |
| `gemini:gemini-3.5-flash-lite` | 50 | 97.0% | 85.1% | +11.9% [+5.8, +18.8] | 0.128 [0.074, 0.198] | 0.125 [0.071, 0.186] | 0.861 [0.756, 0.949] | 0.494 [0.478, 0.500] |
| `groq:openai/gpt-oss-120b` | 50 | 94.4% | 78.7% | +15.7% [+7.9, +26.1] | 0.157 [0.080, 0.261] | 0.171 [0.097, 0.259] | 0.886 [0.811, 0.951] | 0.618 [0.494, 0.750] |
| `ollama:qwen3.5:9b` | 50 | 96.0% | 85.1% | +10.9% [+4.4, +17.7] | 0.116 [0.052, 0.188] | 0.136 [0.077, 0.201] | 0.639 [0.531, 0.752] | 0.481 [0.454, 0.500] |

Diagram for the 1251-case set: `reliability_test_1251cases.svg`
Diagram for the 600-case set: `reliability_test_600cases.svg`
Diagram for the 320-case set: `reliability_test_320cases.svg`
Diagram for the 180-case set: `reliability_test_180cases.svg`
Diagram for the 50-case set: `reliability_test_50cases.svg`
