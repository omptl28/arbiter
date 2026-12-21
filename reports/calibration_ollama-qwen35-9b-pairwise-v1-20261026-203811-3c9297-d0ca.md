# Calibration: `ollama:qwen3.5:9b`

- Run: `ollama-qwen35-9b-pairwise-v1-20261026-203811-3c9297-d0ca` (test split, 1251 cases, 1250 verdicts with a stated confidence)
- Reliability diagram: `reliability_ollama-qwen35-9b-pairwise-v1-20261026-203811-3c9297-d0ca.svg`

One row per (verdict, expert vote) pair, as in the agreement tables. 95% cluster-bootstrap CIs, resampling questions. ECE uses 10 equal-width confidence bins.

| Measure | With ties (as the confidence is defined) | No ties |
|---|---|---|
| Vote pairs | 2340 | 1783 |
| Mean stated confidence | 94.5% | 95.1% |
| Share of votes matched (accuracy) | 63.1% | 80.2% |
| **Overconfidence** (confidence − accuracy) | **+31.4% [+27.5, +35.7]** | +14.9% [+12.2, +17.8] |
| **ECE** | **0.314 [0.276, 0.357]** | 0.152 [0.125, 0.179] |
| MCE (bins with ≥ 20 pairs) | 0.486 | 0.312 |
| Brier score | 0.322 [0.288, 0.361] | 0.175 [0.149, 0.201] |
| AUROC of stated confidence (0.5 = no signal) | 0.627 [0.580, 0.669] | 0.651 [0.605, 0.697] |
| Share of pairs at confidence ≥ 0.95 | 82.8% | 86.2% |

### Order-consistency as a confidence signal

From the position probe (`ollama-qwen35-9b-pairwise-v1+position-20261027-050648-9bdcf6-bf6b`): a verdict is order-consistent if it survives swapping the answers.

| Signal | AUROC, with ties | AUROC, no ties |
|---|---|---|
| Stated confidence | 0.627 [0.580, 0.669] | 0.651 [0.605, 0.697] |
| Order-consistent or not | 0.630 [0.602, 0.657] | 0.652 [0.617, 0.687] |
| Confidence, halved when the verdict flips | 0.696 [0.664, 0.727] | 0.735 [0.697, 0.774] |

Order-consistent verdicts match 71.1% of votes with ties (86.2% without); order-dependent ones 37.9% (55.3%).

### Reliability bins (with ties)

| Confidence | Vote pairs | Mean confidence | Accuracy |
|---|---:|---:|---:|
| 0.3–0.4 | 1 | 0.300 | 0.0% |
| 0.6–0.7 | 48 | 0.601 | 35.4% |
| 0.7–0.8 | 5 | 0.730 | 20.0% |
| 0.8–0.9 | 170 | 0.833 | 34.7% |
| 0.9–1.0 | 2116 | 0.963 | 66.2% |
