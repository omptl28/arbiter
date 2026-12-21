# Leaderboard: MT-Bench human judgments, test split

## Full comparison: 1251 cases

| Judge | Cases scored | Accuracy (no ties) | Kappa (no ties) | Accuracy (with ties) | Kappa (with ties) | $ / 1k judgments |
|---|---:|---|---|---|---|---:|
| `ollama:qwen3.5:9b` | 1250 | 80.2% [77.5, 83.3] | 0.604 [0.550, 0.665] | 63.1% [59.1, 66.9] | 0.404 [0.355, 0.455] | 0.00 |
| `baseline:longer` | 1251 | 70.8% [67.4, 74.2] | 0.417 [0.348, 0.484] | 55.2% [51.1, 58.7] | 0.270 [0.224, 0.316] | 0.00 |
| `baseline:always_a` | 1251 | 50.2% [47.9, 52.7] | 0.000 [0.000, 0.000] | 38.8% [36.3, 41.1] | 0.000 [0.000, 0.000] | 0.00 |
| `baseline:random` | 1251 | 48.0% [44.5, 51.6] | -0.040 [-0.109, 0.033] | 33.0% [30.2, 35.9] | -0.000 [-0.040, 0.040] | 0.00 |

Human-human ceiling on these cases: 81.9% [78.2, 86.2] (no ties), 65.2% [60.7, 69.7] (with ties).

## Sample: 600 cases (same cases for every judge in this table)

Not comparable with the table above: a small sample can be easier or harder than the full split. Compare the judges here only with each other.

| Judge | Cases scored | Accuracy (no ties) | Kappa (no ties) | Accuracy (with ties) | Kappa (with ties) | $ / 1k judgments |
|---|---:|---|---|---|---|---:|
| `gemini:gemini-3.5-flash-lite` | 600 | 85.4% [82.0, 88.5] | 0.707 [0.640, 0.771] | 71.7% [67.9, 75.7] | 0.541 [0.480, 0.600] | 0.00 |

Human-human ceiling on these cases: 82.0% [76.1, 87.6] (no ties), 67.1% [61.1, 73.2] (with ties).

## Sample: 320 cases (same cases for every judge in this table)

Not comparable with the table above: a small sample can be easier or harder than the full split. Compare the judges here only with each other.

| Judge | Cases scored | Accuracy (no ties) | Kappa (no ties) | Accuracy (with ties) | Kappa (with ties) | $ / 1k judgments |
|---|---:|---|---|---|---|---:|
| `groq:openai/gpt-oss-120b` | 320 | 84.6% [79.7, 89.3] | 0.691 [0.594, 0.783] | 69.4% [64.0, 74.5] | 0.492 [0.414, 0.566] | 0.00 |

Human-human ceiling on these cases: 83.4% [75.2, 90.5] (no ties), 69.9% [61.8, 76.6] (with ties).

## Sample: 180 cases (same cases for every judge in this table)

Not comparable with the table above: a small sample can be easier or harder than the full split. Compare the judges here only with each other.

| Judge | Cases scored | Accuracy (no ties) | Kappa (no ties) | Accuracy (with ties) | Kappa (with ties) | $ / 1k judgments |
|---|---:|---|---|---|---|---:|
| `gemini:gemini-3.5-flash-lite` | 180 | 90.5% [86.3, 94.3] | 0.809 [0.721, 0.885] | 77.9% [73.2, 82.2] | 0.629 [0.562, 0.691] | 0.00 |
| `groq:openai/gpt-oss-120b` | 180 | 86.8% [80.7, 91.9] | 0.723 [0.591, 0.830] | 73.7% [67.1, 79.9] | 0.544 [0.445, 0.637] | 0.00 |

Human-human ceiling on these cases: 89.6% [80.8, 96.7] (no ties), 78.5% [69.5, 86.6] (with ties).

## Sample: 50 cases (same cases for every judge in this table)

Not comparable with the table above: a small sample can be easier or harder than the full split. Compare the judges here only with each other.

| Judge | Cases scored | Accuracy (no ties) | Kappa (no ties) | Accuracy (with ties) | Kappa (with ties) | $ / 1k judgments |
|---|---:|---|---|---|---|---:|
| `ollama:qwen3.5:9b` | 50 | 93.9% [89.6, 98.3] | 0.878 [0.766, 0.966] | 85.1% [77.8, 91.6] | 0.741 [0.612, 0.843] | 0.00 |
| `gemini:gemini-3.5-flash-lite` | 50 | 93.8% [88.4, 98.6] | 0.877 [0.745, 0.970] | 85.1% [77.6, 91.7] | 0.744 [0.617, 0.853] | 0.00 |
| `groq:openai/gpt-oss-120b` | 50 | 88.9% [78.3, 96.1] | 0.777 [0.530, 0.921] | 78.7% [67.6, 87.4] | 0.629 [0.434, 0.768] | 0.00 |
| `baseline:longer` | 50 | 70.7% [56.2, 82.2] | 0.412 [0.123, 0.635] | 63.8% [51.5, 75.6] | 0.364 [0.138, 0.556] | 0.00 |
| `baseline:always_a` | 50 | 54.9% [35.2, 75.0] | 0.000 [0.000, 0.000] | 47.9% [31.5, 64.8] | 0.000 [0.000, 0.000] | 0.00 |
| `baseline:random` | 50 | 34.8% [17.1, 54.4] | -0.292 [-0.622, 0.072] | 21.3% [11.8, 31.9] | -0.143 [-0.269, -0.013] | 0.00 |

Human-human ceiling on these cases: 98.2% [93.9, 100.0] (no ties), 83.8% [70.9, 96.1] (with ties).
