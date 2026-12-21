# Judging modes compared: MT-Bench expert votes, test split

A score mode's verdict on a pair is the comparison of the two answers' scores (equal = tie). Within a group of rows, every mode uses the same pairs and votes. 95% cluster-bootstrap CIs. Comparisons on fewer than 30 pairs are left out; when a judge's pairwise run covers too few of its score-mode pairs, its score modes are compared without it.

## All test pairs: pairwise vs single answer

### Each judge on its own largest common set

| Judge | Mode | Pairs | Accuracy, no ties | κ, no ties | Accuracy, with ties | Judge ties |
|---|---|---:|---|---|---|---:|
| `gemini:gemini-3.5-flash-lite` | pairwise | 65 | 94.4% [91.4, 98.4] | 0.887 [0.818, 0.968] | 69.0% [61.0, 77.0] | 15.4% |
| `gemini:gemini-3.5-flash-lite` | single answer (1-10) | 65 | 94.4% [91.1, 98.5] | 0.887 [0.816, 0.969] | 70.8% [62.5, 81.2] | 18.5% |
| baseline: prefer longer | pairwise | 65 | 71.4% [53.1, 87.2] | 0.428 [0.056, 0.742] | 48.7% [32.3, 65.2] | |
| expert vs expert (ceiling) | | 65 | 95.0% [87.9, 100.0] | 0.881 [0.747, 1.000] | 70.3% [56.6, 86.6] | |
| `groq:openai/gpt-oss-120b` | pairwise | 34 | 92.3% [82.8, 98.1] | 0.846 [0.648, 0.960] | 59.7% [43.5, 72.6] | 5.9% |
| `groq:openai/gpt-oss-120b` | single answer (1-10) | 34 | 69.7% [44.0, 96.3] | 0.360 [0.034, 0.891] | 51.6% [42.0, 60.0] | 32.4% |
| baseline: prefer longer | pairwise | 34 | 59.5% [42.6, 84.4] | 0.190 [-0.157, 0.688] | 40.3% [27.4, 57.2] | |
| expert vs expert (ceiling) | | 34 | 92.6% [63.6, 100.0] | 0.822 [0.255, 1.000] | 70.0% [42.9, 88.2] | |
| `ollama:qwen3.5:9b` | pairwise | 1250 | 80.2% [77.5, 83.3] | 0.604 [0.550, 0.665] | 63.1% [59.1, 66.9] | 3.2% |
| `ollama:qwen3.5:9b` | single answer (1-10) | 1250 | 82.2% [79.1, 85.3] | 0.644 [0.580, 0.705] | 57.7% [54.2, 61.4] | 27.4% |
| baseline: prefer longer | pairwise | 1250 | 70.8% [67.3, 74.1] | 0.416 [0.346, 0.482] | 55.1% [51.1, 58.7] | |
| expert vs expert (ceiling) | | 1250 | 81.9% [78.2, 86.2] | 0.638 [0.562, 0.723] | 65.2% [60.7, 69.7] | |

### Same pairs for every judge

| Judge | Mode | Pairs | Accuracy, no ties | κ, no ties | Accuracy, with ties | Judge ties |
|---|---|---:|---|---|---|---:|
| `gemini:gemini-3.5-flash-lite` | pairwise | 34 | 92.1% [82.1, 98.1] | 0.842 [0.628, 0.961] | 62.9% [46.9, 74.0] | 11.8% |
| `gemini:gemini-3.5-flash-lite` | single answer (1-10) | 34 | 91.9% [82.1, 98.0] | 0.837 [0.632, 0.958] | 64.5% [46.2, 81.0] | 17.6% |
| `groq:openai/gpt-oss-120b` | pairwise | 34 | 92.3% [82.8, 98.1] | 0.846 [0.648, 0.960] | 59.7% [43.5, 72.6] | 5.9% |
| `groq:openai/gpt-oss-120b` | single answer (1-10) | 34 | 69.7% [44.0, 96.3] | 0.360 [0.034, 0.891] | 51.6% [42.0, 60.0] | 32.4% |
| `ollama:qwen3.5:9b` | pairwise | 34 | 95.0% [87.5, 100.0] | 0.900 [0.749, 1.000] | 61.3% [41.5, 74.0] | 2.9% |
| `ollama:qwen3.5:9b` | single answer (1-10) | 34 | 85.7% [76.2, 92.9] | 0.714 [0.496, 0.851] | 41.9% [25.4, 58.8] | 26.5% |
| baseline: prefer longer | pairwise | 34 | 59.5% [42.6, 84.4] | 0.190 [-0.157, 0.688] | 40.3% [27.4, 57.2] | |
| expert vs expert (ceiling) | | 34 | 92.6% [63.6, 100.0] | 0.822 [0.255, 1.000] | 70.0% [42.9, 88.2] | |

## Math, reasoning and coding pairs (gold answers exist): all three modes

### Each judge on its own largest common set

| Judge | Mode | Pairs | Accuracy, no ties | κ, no ties | Accuracy, with ties | Judge ties |
|---|---|---:|---|---|---|---:|
| `gemini:gemini-3.5-flash-lite` | pairwise | 65 | 94.4% [91.4, 98.4] | 0.887 [0.818, 0.968] | 69.0% [61.0, 77.0] | 15.4% |
| `gemini:gemini-3.5-flash-lite` | single answer (1-10) | 65 | 94.4% [91.1, 98.5] | 0.887 [0.816, 0.969] | 70.8% [62.5, 81.2] | 18.5% |
| `gemini:gemini-3.5-flash-lite` | reference-based (1-10) | 65 | 93.2% [90.4, 97.0] | 0.863 [0.795, 0.937] | 66.4% [57.6, 75.5] | 10.8% |
| baseline: prefer longer | pairwise | 65 | 71.4% [53.1, 87.2] | 0.428 [0.056, 0.742] | 48.7% [32.3, 65.2] | |
| expert vs expert (ceiling) | | 65 | 95.0% [87.9, 100.0] | 0.881 [0.747, 1.000] | 70.3% [56.6, 86.6] | |
| `groq:openai/gpt-oss-120b` | pairwise | 34 | 92.3% [82.8, 98.1] | 0.846 [0.648, 0.960] | 59.7% [43.5, 72.6] | 5.9% |
| `groq:openai/gpt-oss-120b` | single answer (1-10) | 34 | 69.7% [44.0, 96.3] | 0.360 [0.034, 0.891] | 51.6% [42.0, 60.0] | 32.4% |
| `groq:openai/gpt-oss-120b` | reference-based (1-10) | 34 | 91.2% [73.3, 100.0] | 0.824 [0.494, 1.000] | 74.2% [66.7, 79.4] | 38.2% |
| baseline: prefer longer | pairwise | 34 | 59.5% [42.6, 84.4] | 0.190 [-0.157, 0.688] | 40.3% [27.4, 57.2] | |
| expert vs expert (ceiling) | | 34 | 92.6% [63.6, 100.0] | 0.822 [0.255, 1.000] | 70.0% [42.9, 88.2] | |
| `ollama:qwen3.5:9b` | pairwise | 464 | 80.7% [74.9, 85.6] | 0.612 [0.494, 0.713] | 55.4% [47.2, 62.5] | 5.6% |
| `ollama:qwen3.5:9b` | single answer (1-10) | 464 | 82.8% [76.0, 88.6] | 0.657 [0.520, 0.771] | 53.9% [48.2, 59.9] | 30.2% |
| `ollama:qwen3.5:9b` | reference-based (1-10) | 464 | 92.6% [89.3, 95.8] | 0.851 [0.784, 0.914] | 68.5% [63.2, 72.9] | 36.4% |
| baseline: prefer longer | pairwise | 464 | 75.0% [68.9, 80.5] | 0.501 [0.378, 0.611] | 49.6% [40.8, 57.5] | |
| expert vs expert (ceiling) | | 464 | 93.5% [88.3, 96.9] | 0.870 [0.766, 0.938] | 73.3% [66.7, 79.6] | |

### Same pairs for every judge

| Judge | Mode | Pairs | Accuracy, no ties | κ, no ties | Accuracy, with ties | Judge ties |
|---|---|---:|---|---|---|---:|
| `gemini:gemini-3.5-flash-lite` | pairwise | 34 | 92.1% [82.1, 98.1] | 0.842 [0.628, 0.961] | 62.9% [46.9, 74.0] | 11.8% |
| `gemini:gemini-3.5-flash-lite` | single answer (1-10) | 34 | 91.9% [82.1, 98.0] | 0.837 [0.632, 0.958] | 64.5% [46.2, 81.0] | 17.6% |
| `gemini:gemini-3.5-flash-lite` | reference-based (1-10) | 34 | 92.1% [82.1, 98.1] | 0.842 [0.628, 0.961] | 64.5% [47.3, 78.1] | 14.7% |
| `groq:openai/gpt-oss-120b` | pairwise | 34 | 92.3% [82.8, 98.1] | 0.846 [0.648, 0.960] | 59.7% [43.5, 72.6] | 5.9% |
| `groq:openai/gpt-oss-120b` | single answer (1-10) | 34 | 69.7% [44.0, 96.3] | 0.360 [0.034, 0.891] | 51.6% [42.0, 60.0] | 32.4% |
| `groq:openai/gpt-oss-120b` | reference-based (1-10) | 34 | 91.2% [73.3, 100.0] | 0.824 [0.494, 1.000] | 74.2% [66.7, 79.4] | 38.2% |
| `ollama:qwen3.5:9b` | pairwise | 34 | 95.0% [87.5, 100.0] | 0.900 [0.749, 1.000] | 61.3% [41.5, 74.0] | 2.9% |
| `ollama:qwen3.5:9b` | single answer (1-10) | 34 | 85.7% [76.2, 92.9] | 0.714 [0.496, 0.851] | 41.9% [25.4, 58.8] | 26.5% |
| `ollama:qwen3.5:9b` | reference-based (1-10) | 34 | 91.4% [80.0, 98.0] | 0.828 [0.559, 0.959] | 75.8% [65.3, 83.8] | 35.3% |
| baseline: prefer longer | pairwise | 34 | 59.5% [42.6, 84.4] | 0.190 [-0.157, 0.688] | 40.3% [27.4, 57.2] | |
| expert vs expert (ceiling) | | 34 | 92.6% [63.6, 100.0] | 0.822 [0.255, 1.000] | 70.0% [42.9, 88.2] | |

## Paired differences between modes

Same pairs and the same expert votes for both modes, ties included; cluster bootstrap over questions.

| Judge | Comparison | Pairs | Pairs from | Difference (points) |
|---|---|---:|---|---|
| `gemini:gemini-3.5-flash-lite` | reference-based (1-10) − pairwise | 65 | math, reasoning, coding | -2.7 [-5.9, +0.0] |
| `gemini:gemini-3.5-flash-lite` | reference-based (1-10) − single answer (1-10) | 134 | math, reasoning, coding | -4.3 [-7.7, -1.0] |
| `gemini:gemini-3.5-flash-lite` | single answer (1-10) − pairwise | 65 | math, reasoning, coding | +1.8 [-1.8, +6.8] |
| `gemini:gemini-3.5-flash-lite` | single answer (1-10) − pairwise | 65 | all test pairs | +1.8 [-1.8, +6.8] |
| `groq:openai/gpt-oss-120b` | reference-based (1-10) − pairwise | 34 | math, reasoning, coding | +14.5 [+1.7, +28.8] |
| `groq:openai/gpt-oss-120b` | reference-based (1-10) − single answer (1-10) | 134 | math, reasoning, coding | +11.7 [-4.2, +25.8] |
| `groq:openai/gpt-oss-120b` | single answer (1-10) − pairwise | 34 | math, reasoning, coding | -8.1 [-27.4, +9.4] |
| `groq:openai/gpt-oss-120b` | single answer (1-10) − pairwise | 34 | all test pairs | -8.1 [-27.4, +9.4] |
| `ollama:qwen3.5:9b` | reference-based (1-10) − pairwise | 464 | math, reasoning, coding | +13.0 [+4.9, +20.8] |
| `ollama:qwen3.5:9b` | reference-based (1-10) − single answer (1-10) | 464 | math, reasoning, coding | +14.6 [+7.4, +21.7] |
| `ollama:qwen3.5:9b` | single answer (1-10) − pairwise | 464 | math, reasoning, coding | -1.5 [-6.7, +4.0] |
| `ollama:qwen3.5:9b` | single answer (1-10) − pairwise | 1250 | all test pairs | -5.4 [-8.8, -1.8] |
