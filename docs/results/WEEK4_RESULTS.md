# Week 4 results: pointwise and reference-based modes, calibration

**Plan goal:** pointwise and reference-based modes, then calibration (ECE, reliability diagram).
**Done when:** all three modes scored; reliability diagram renders.

**Status: done, on real data, at $0.** All three judging modes (pairwise, pointwise and reference-based) have been scored against human labels by all three free judges, and calibration has been measured on the pairwise runs:
- **Pairwise:** Weeks 1–3.
- **Pointwise:** MT-Bench single-answer 1–10, and HelpSteer2's five criteria on 0–4.
- **Reference-based:** 1–10 against a gold answer.
- **Calibration:** ECE, MCE, Brier, overconfidence and AUROC.

The reliability diagram renders as a standalone SVG with light and dark modes and hover tooltips.

Headlines (test split, 95% cluster-bootstrap CIs):
- **Gold answers help on math, reasoning and coding.**
  - Qwen 3.5 9B (local, 464 pairs): agreement with expert votes (ties included) goes from 55.4% pairwise and 53.9% single-answer to **68.5%** when it gets the gold answer. That is a paired gain of **+13.0 points [+4.9, +20.8]** over pairwise, against an expert-vs-expert ceiling of 73.3%.
  - Groq gpt-oss-120b (134 pairs): 59.3% → **71.0%** (+11.7 [−4.2, +25.8], not significant on 6 questions).
  - Gemini 3.5 Flash-Lite (134 pairs): 65.8% → 61.5% (−4.3 [−7.7, −1.0], an interval resting on only 6 questions).
- **Single-answer grading costs Qwen agreement overall** (all 1,250 test pairs): 57.7% vs 63.1% for pairwise, a paired difference of **−5.4 points [−8.8, −1.8]**. It gives the same score to both answers on 27% of pairs. On the pairs where it commits, it agrees with the experts slightly more often than pairwise does (82.2% vs 80.2%, no ties).
- **Every free judge is overconfident.**
  - Qwen (full split) states a mean confidence of 94.5% but matches 63.1% of expert votes: **ECE 0.314 [0.276, 0.357]**, overconfidence +31.4 points.
  - Its stated confidence carries weak signal (AUROC 0.627). Whether the verdict survives an answer swap (Week 3's position probe) carries just as much (0.630). Combining the two gives **0.696 [0.664, 0.727]**.
  - On the 50-case sample, ECE is Gemini 0.128, Groq 0.157 and Qwen 0.116. Gemini and Groq rank their own mistakes far better (AUROC 0.861 and 0.886).
- **HelpSteer2 (human 0–4 ratings): judges track the ratings moderately.**
  - Qwen on 792 responses: helpfulness Spearman **0.361 [0.290, 0.428]**, QWK 0.422, within one point 74.2%.
  - The length baseline reaches only 0.136 on helpfulness but 0.588 on verbosity, so verbosity is the one criterion that length alone predicts well.
  - On the same 60 responses, Gemini, Groq and Qwen are within noise of each other on helpfulness (ρ 0.43, 0.46, 0.41).

Date: 2026-10-27.

---

## 1. Deliverables

| Deliverable | What was built | Where | Evidence | State |
|---|---|---|---|---|
| Score-mode data | `mtbench_single` (672 test answers: every model's answer to every test question and turn). `mtbench_reference` (questions 101–130 with a gold answer: 252 test answers; human gold for 228, GPT-4's for 24). `helpsteer2` (validation set, 816 test / 222 dev responses, split by prompt hash) | `arbiter/data/scoresets.py`, `arbiter/data/datasets.py` | Downloads SHA-256 pinned; real-data test | Done |
| Pointwise mode | `pointwise@v1`: one score per HelpSteer2 criterion (helpfulness, correctness, coherence, complexity, verbosity), 0–4. `single@v1`: one overall score, 1–10 | `arbiter/templates/pointwise_v1.toml`, `single_v1.toml`, `arbiter/judges/llm_judge.py` (`ScoreLLMJudge`) | 792 / 816 Qwen responses parsed; 72 / 72 hosted | Done |
| Reference-based mode | `reference@v1`: score 1–10 against a gold answer, with a rationale. Turn 2 shows both turns' gold | `arbiter/templates/reference_v1.toml`, `templates/__init__.py` (`render_score`) | 252 / 252 Qwen, 72 / 72 each hosted | Done |
| Strict score parsing | Exact criteria, whole numbers within the scale; bools and strings are rejected; up to two repair turns | `arbiter/parsing.py` (`parse_scores`) | Tests | Done |
| Score metrics (rank correlation) | Spearman, Kendall τ-b, Pearson, quadratic-weighted κ, exact and within-1 agreement; within-prompt pair accuracy. On MT-Bench, scores become pairwise verdicts so expert votes and the ceiling apply unchanged | `arbiter/metrics/scores.py`, `arbiter/score_report.py` | Hand-computed tests; length baseline reproduces pairwise prefer-longer exactly (70.8% / 55.2%) | Done |
| Modes table | Pairwise vs single-answer vs reference-based on the same pairs and votes, with the length baseline and the expert ceiling on the same pairs | `score_report.modes_table`, `arbiter modes` | `reports/modes_test.md` | Done |
| Calibration | Vote-level (confidence, matched) pairs; ECE (10 equal-width bins), MCE (bins with ≥ 20 pairs), Brier, overconfidence, AUROC; order-consistency as a second signal; all with cluster-bootstrap CIs | `arbiter/metrics/calibration.py`, `arbiter/calibration_report.py`, `arbiter calibration` | `reports/calibration_*.md`, `reports/calibration_table_test.md` | Done |
| Reliability diagram | Standalone SVG: accuracy vs confidence per judge, the diagonal, a log-scale count panel, hollow points for thin bins, hover tooltips, light and dark mode | `arbiter/plots.py` | `reports/reliability_test_1251cases.svg`, `reports/reliability_test_50cases.svg`; well-formed XML test; checked by eye | Done |
| Old runs unaffected | Score fields enter the template hash and `groups` enters the fingerprint only when set | `arbiter/templates/__init__.py`, `arbiter/config.py` | `pairwise@v1` keeps hash d94eefbe027e; cached pairwise re-run: same fingerprint, 1,251 / 1,251 identical | Done |

---

## 2. Tasks performed

1. Downloaded the FastChat MT-Bench questions and GPT-4 reference answers, and the HelpSteer2 validation set. Pinned their hashes and wrote the loaders and a dataset registry (name → mode, loader, fingerprint).
2. Added `ScoreCase` and `Verdict.scores`, and migrated the result store (a `scores_json` column added to old databases).
3. Wrote and locked three templates after reading the rendered prompts. Refactored the LLM judge so pairwise and score judging share one repair loop, then confirmed the pairwise path is unchanged (cached re-run, identical verdicts).
4. Added `--dataset` and `--groups` (sample whole questions or prompts) and a compatibility check (template mode must match the dataset; probes stay pairwise-only).
5. Wrote the score metrics, the per-run score report, the modes table, the calibration metrics and report, and the SVG reliability diagram. Tests for each.
6. Ran instant baselines (length, random) on all three score datasets as sanity checks.
7. Ran Gemini and Groq on a 6-question sample of the reference set (72 answers, 134 pairs, 231 expert votes) in single-answer and reference modes, and on 30 HelpSteer2 prompts (60 responses) in pointwise mode. All runs were within the free quotas.
8. Ran Qwen locally on everything: reference (252), single-answer (672), pointwise (816), about 4.3 hours in all.
9. Generated the reports, the modes table and the calibration table. Computed paired mode differences with cluster-bootstrap CIs (section 3.1).

---

## 3. Results

95% cluster-bootstrap CIs, resampling questions (MT-Bench) or prompts (HelpSteer2). Test split only.

### 3.1 Judging modes on MT-Bench expert votes

A score mode's verdict on a pair is the comparison of the two answers' scores; equal scores mean a tie. That lets the score modes be checked against the same expert votes and ceiling as pairwise. **Read the "with ties" column:** score modes tie far more often than pairwise does, and the "no ties" setup drops every pair the judge called a tie. That leaves each mode a different, easier set of votes.

**Math, reasoning and coding pairs (questions with a gold answer)**

| Judge | Pairs | Pairwise | Single answer (1–10) | Reference-based (1–10) | Judge ties (ref.) | Prefer longer | Expert ceiling |
|---|---:|---|---|---|---:|---|---|
| **Qwen 3.5 9B** | 464 | 55.4% [47.2, 62.5] | 53.9% [48.2, 59.9] | **68.5% [63.2, 72.9]** | 36.4% | 49.6% | 73.3% |
| Groq gpt-oss-120b | 134 | n/a¹ | 59.3% [51.2, 67.7] | **71.0% [62.5, 78.3]** | 47.0% | 46.8% | 69.2% |
| Gemini 3.5 Flash-Lite | 134 | n/a¹ | 65.8% [60.5, 71.4] | 61.5% [54.9, 69.0] | 18.7% | 46.8% | 69.2% |
| Qwen 3.5 9B | 134 | n/a¹ | 49.4% [42.8, 57.7] | 66.7% [57.2, 74.0] | 38.1% | 46.8% | 69.2% |

Accuracy with ties included: the share of (verdict, expert vote) pairs that match.
¹ The hosted judges' pairwise runs (Week 1) cover a different 50-case sample, which overlaps these pairs too little to compare.

The same rows without ties (each mode on its own non-tie votes):

| Judge | Pairs | Pairwise | Single answer | Reference-based | Expert ceiling |
|---|---:|---|---|---|---|
| Qwen | 464 | 80.7% [74.9, 85.6] | 82.8% [76.0, 88.6] | **92.6% [89.3, 95.8]** | 93.5% |
| Groq | 134 | | 82.5% [75.0, 90.8] | 92.4% [85.0, 100.0] | 93.3% |
| Gemini | 134 | | 91.4% [86.8, 97.2] | 93.0% [89.2, 97.4] | 93.3% |

**Paired differences** (same pairs and votes, ties included; cluster bootstrap over questions):

| Comparison | Pairs | Difference |
|---|---:|---|
| Qwen: reference − pairwise | 464 | **+13.0 [+4.9, +20.8]** |
| Qwen: reference − single answer | 464 | **+14.6 [+7.4, +21.7]** |
| Qwen: single answer − pairwise | 464 | −1.5 [−6.7, +4.0] |
| Groq: reference − single answer | 134 | +11.7 [−4.2, +25.8] |
| Gemini: reference − single answer | 134 | −4.3 [−7.7, −1.0] |
| Qwen: single answer − pairwise, **all test pairs** | 1,250 | **−5.4 [−8.8, −1.8]** |

- **The gold answer is what helps Qwen**, not grading one answer at a time: single-answer and pairwise are level on these pairs, and reference-based beats both by 13–15 points. With the gold answer, Qwen's no-ties agreement (92.6%) is at the expert-vs-expert level (93.5%).
- **For the hosted judges the sample is too small to settle it.** The 134 pairs come from only 6 questions, and the bootstrap resamples questions, so these intervals are rough. Groq gains about as much as Qwen but its interval includes zero. Gemini is already strong without the gold answer and loses a little with it: its ties land on the experts' ties less often with the gold answer (49% of the votes on its tied pairs are expert ties, against 59% without).
- **Across all test pairs, single-answer grading costs Qwen 5.4 points with ties, because its ties fall in the wrong places.** It gives both answers the same score on 27.4% of pairs, about as often as the experts vote tie (22.7% of votes). But only 33.5% of the expert votes on Qwen's tied pairs are ties, against 59–64% for its pairwise and reference-based ties. On the pairs where it does separate the answers, it is right as often as pairwise (82.2% vs 80.2% without ties).
- **Win rates.** Spearman ρ between each answer's score and its expert win rate:

  | Judge | Single answer | Reference-based |
  |---|---|---|
  | Qwen | 0.512 (all 672 answers) | 0.664 (252 answers) |
  | Groq | 0.599 | 0.754 |
  | Gemini | 0.667 | 0.717 |

  The length baseline reaches 0.369.
- Qwen's single-answer scores are bimodal: 2 and 10 are its most common scores (196 and 164 of 672). It uses the middle of the scale little.

### 3.2 Pointwise mode on HelpSteer2 human ratings (0–4)

**Qwen, 792 responses** (24 of 816 failed to parse, see section 5):

| Criterion | Spearman ρ | Kendall τ-b | QWK | Exact | Within 1 | Judge mean | Human mean | Length baseline ρ |
|---|---|---|---|---|---|---:|---:|---|
| Helpfulness | **0.361 [0.290, 0.428]** | 0.311 | 0.422 | 38.8% | 74.2% | 2.72 | 2.90 | 0.136 |
| Correctness | 0.344 [0.274, 0.412] | 0.298 | 0.391 | 40.9% | 72.3% | 2.78 | 3.00 | 0.152 |
| Coherence | 0.285 [0.202, 0.362] | 0.276 | 0.313 | 71.0% | 95.1% | 3.77 | 3.67 | −0.019 |
| Complexity | 0.314 [0.240, 0.388] | 0.295 | 0.312 | 54.8% | 96.5% | 1.64 | 1.65 | 0.393 |
| Verbosity | 0.444 [0.375, 0.508] | 0.415 | 0.438 | 62.4% | 94.9% | 2.02 | 1.94 | **0.588** |

**All three judges on the same 60 responses** (Spearman ρ / QWK):

| Criterion | Gemini | Groq | Qwen |
|---|---|---|---|
| Helpfulness | 0.431 / 0.636 | 0.458 / 0.467 | 0.406 / 0.500 |
| Correctness | **0.523 / 0.670** | 0.170 / 0.305 | 0.462 / 0.534 |
| Coherence | 0.612 / 0.718 | 0.507 / 0.545 | 0.491 / 0.570 |
| Complexity | 0.154 / 0.167 | 0.163 / 0.135 | 0.134 / 0.103 |
| Verbosity | 0.496 / 0.432 | **0.677 / 0.607** | 0.463 / 0.489 |

Helpfulness intervals at n = 60 are wide (about ±0.2), so the judges can't be ranked on it.

**Within-prompt pairs.** Each HelpSteer2 prompt has two responses. Where the humans rated them differently, does the judge's score order them the same way?

| Judge (responses) | Criterion | Pairs | Judge ties | Accuracy, judge ties dropped | Accuracy, a tie counts half |
|---|---|---:|---:|---|---|
| Qwen (792) | Helpfulness | 283 | 45.2% | 76.8% [69.7, 83.2] | 64.7% [60.6, 68.6] |
| Qwen (792) | Correctness | 273 | 38.8% | 68.9% [61.7, 75.5] | 61.5% [57.0, 65.9] |
| Length baseline (816) | Helpfulness | 297 | 0% | 60.6% [55.2, 66.0] | 60.6% |
| Gemini / Groq / Qwen (60) | Helpfulness | 21 | 52% / 43% / 38% | 80% / 83% / 77% | 64% / 69% / 67% |

- **Verbosity is the one rating that length alone predicts well** (ρ 0.59). Every judge beats length on helpfulness, correctness and coherence. On complexity, length does as well as Qwen (0.39 vs 0.31), and all judges are weak there.
- **Ratings are compressed.** Judges put most responses at the top of coherence (Qwen gives 4 to 84%) and in the middle of verbosity, as the humans do. That keeps "within 1" high (95%) and correlation low on those criteria.
- **On choosing the better of two responses,** Qwen is not clearly ahead of "pick the longer one" once its many ties are counted as half (64.7% vs 60.6%, overlapping intervals). It is well ahead on the pairs where it commits (76.8%).
- HelpSteer2 releases one averaged rating per response, so there is no human-vs-human ceiling for this set.

### 3.3 Calibration of stated confidence (pairwise runs)

The pairwise template asks for `confidence`: "probability your verdict matches an expert". Each (verdict, expert vote) pair is one calibration point. Its target is whether the vote matches, ties included, because that is how the confidence is defined.

| Judge | Cases | Mean confidence | Accuracy | Overconfidence | **ECE** | Brier | AUROC, confidence | AUROC, order-consistency |
|---|---:|---:|---:|---|---|---|---|---|
| **Qwen 3.5 9B** | 1,251 | 94.5% | 63.1% | **+31.4 [+27.5, +35.6]** | **0.314 [0.275, 0.356]** | 0.322 | 0.627 [0.579, 0.669] | 0.630 [0.602, 0.653] |
| Gemini 3.5 Flash-Lite | 50 | 97.0% | 85.1% | +11.9 [+5.8, +18.8] | 0.128 [0.074, 0.198] | 0.125 | **0.861 [0.756, 0.949]** | 0.494 |
| Groq gpt-oss-120b | 50 | 94.4% | 78.7% | +15.7 [+7.9, +26.1] | 0.157 [0.080, 0.261] | 0.171 | **0.886 [0.811, 0.951]** | 0.618 |
| Qwen 3.5 9B | 50 | 96.0% | 85.1% | +10.9 [+4.4, +17.7] | 0.116 [0.052, 0.188] | 0.136 | 0.639 [0.531, 0.752] | 0.481 |

Compare judges only within the same case count. The 50-case sample is easy: the experts agree with each other on 98% of it.

**Qwen's reliability bins (full split, ties included):**

| Stated confidence | Vote pairs | Mean confidence | Matched |
|---|---:|---:|---:|
| 0.6–0.7 | 48 | 0.601 | 35.4% |
| 0.8–0.9 | 170 | 0.833 | 34.7% |
| 0.9–1.0 | **2,116** | 0.963 | 66.2% |

The 0.3–0.4 bin (1 pair) and the 0.7–0.8 bin (5 pairs) are too small to read.

![Reliability diagram, full test split](../../reports/reliability_test_1251cases.svg)

- **Qwen says ≥ 0.95 on 83% of its verdicts,** and those match the experts 66% of the time. Without ties its ECE halves (0.152), because much of the gap comes from it rarely saying "tie" while the experts often do.
- **Its confidence ranks right and wrong verdicts only weakly** (AUROC 0.627; 0.5 is no signal). Verdicts it gives at 0.8–0.9 are no more accurate than those at 0.6–0.7.
- **Order-consistency is as informative as stated confidence, and the two combine.** Order-consistent verdicts match 71.1% of votes with ties (86.2% without); order-dependent ones 37.9% (55.3%). Halving the confidence when the verdict flips under a swap gives AUROC **0.696 [0.664, 0.727]** with ties and **0.735 [0.697, 0.774]** without, up from 0.627 and 0.651. The signal costs one extra call per case.
- **The hosted judges are overconfident too, but their confidence ranks their own mistakes far better** (AUROC 0.86–0.89 vs Qwen's 0.64 on the same 50 cases). On that sample their verdicts almost never flip, so order-consistency carries no signal there (≈ 0.5).
- Calibration is measured for pairwise verdicts only. The score templates do not ask for a confidence.

---

## 4. Checks

| Check | Result |
|---|---|
| Tests | **211 passing** (Week 4 added `tests/test_modes.py`, 24 tests including a real-data end-to-end run, and `tests/test_calibration.py`, 5 tests: ECE, MCE and Brier by hand, the top-bin edge, AUROC, confidence pairs per setup, SVG well-formed and escaped) |
| Length baseline, scored one answer at a time | Reproduces pairwise prefer-longer exactly: 70.8% no ties, 55.2% with ties |
| Length vs HelpSteer2 ratings | Verbosity ρ 0.59, helpfulness 0.14: the data behaves as expected |
| Pairwise path unchanged by the refactor | Same fingerprint, 1,302 cache hits and 0 misses, `compare` 1,251 / 1,251 identical; `pairwise@v1` hash unchanged |
| Old fingerprints | Unchanged (`groups` and the score fields enter only when set) |
| Reliability diagram | Well-formed SVG; light and dark mode; tooltips on every point and bar; checked by eye for label collisions |
| Cost | **$0.** Gemini and Groq stayed in their free tiers (about 175K Groq tokens that day); Qwen is local |

---

## 5. Problems found and fixed

| Problem | Fix |
|---|---|
| The first modes table compared the hosted judges on 7 pairs: their Week 1 pairwise runs barely overlap the reference sample | Comparisons under 30 pairs are dropped, and a judge falls back to its score modes on their larger common set |
| No-ties accuracy made score modes look better than they are, since every judge tie is dropped | The results lead with ties included, and paired differences are computed on identical votes |
| The x-axis label collided with the count panel, the right-margin labels were truncated, and labels overlapped | More gap between panels, summaries split into short lines, labels nudged 64 px apart, the count axis rounded up to the next power of ten, only well-filled bins joined by a line |
| A test took 75 s: a set was rebuilt inside a filter | Hoisted it; the suite runs in 3 s |
| **Qwen dropped the final `}` on 24 of 816 pointwise replies** (2.9%), even after two repair turns; each reply is otherwise valid JSON | Left as `parse_failed`. The parser stays strict and was not changed after seeing results. Coverage is reported (792 / 816). Section 8 lists a tolerant parser for a v2 template |

---

## 6. Artifacts

| Kind | Path or ID |
|---|---|
| Modes table | `reports/modes_test.md` |
| Calibration table and diagrams | `reports/calibration_table_test.md`, `reports/reliability_test_1251cases.svg`, `reports/reliability_test_50cases.svg` |
| Qwen calibration report | `reports/calibration_ollama-qwen35-9b-pairwise-v1-20261026-203811-3c9297-d0ca.md` / `.json` / `reliability_….svg` |
| Qwen reference | `ollama-qwen35-9b-reference-v1-20261027-223624-c7b5cf-1ecb` |
| Qwen single answer | `ollama-qwen35-9b-single-v1-20261027-232903-44e447-2a95` |
| Qwen pointwise (HelpSteer2) | `ollama-qwen35-9b-pointwise-v1-20261028-004718-9aee91-e8d5` |
| Gemini reference / single / pointwise | `gemini35flashlite-reference-v1-20261027-230721-106c29-3ddd` / `gemini35flashlite-single-v1-20261027-231337-33d3b5-7032` / `gemini35flashlite-pointwise-v1-20261027-231959-b1dc46-e9ae` |
| Groq reference / single / pointwise | `groq-gptoss120b-reference-v1-20261027-230721-b41a02-404d` / `groq-gptoss120b-single-v1-20261027-232507-1d0182-c899` / `groq-gptoss120b-pointwise-v1-20261027-234253-5e3a0d-99d0` |
| Length baseline score runs | `baseline-longer-20261027-225947-1a5e85-a18a` (single), `baseline-longer-20261027-225948-afdfaf-572b` (HelpSteer2), `baseline-longer-20261027-225948-f194a5-df77` (reference) |
| Per-run score reports | `reports/<run_id>.md` / `.json` for each run above |
| Configs | `configs/{ollama_qwen35_9b,gemini_flash_lite,groq_gptoss120b}_{single,reference,pointwise}.toml` |
| Templates | `arbiter/templates/{pointwise,single,reference}_v1.toml` (hashes b88e86a7f7a4, 9476c54fe995, 12a165944d97) |
| Code | `arbiter/data/scoresets.py`, `arbiter/data/datasets.py`, `arbiter/metrics/scores.py`, `arbiter/metrics/calibration.py`, `arbiter/score_report.py`, `arbiter/calibration_report.py`, `arbiter/plots.py` |
| Data | `data/raw/fastchat_mtbench/` (questions, GPT-4 references), `data/raw/helpsteer2/validation.jsonl.gz` |

## 7. Reproduce

```bash
./scripts/start_ollama.sh
# Qwen, local (about 4.3 hours in all; cached re-runs take seconds)
caffeinate -dims .venv/bin/arbiter run configs/ollama_qwen35_9b_reference.toml
caffeinate -dims .venv/bin/arbiter run configs/ollama_qwen35_9b_single.toml
caffeinate -dims .venv/bin/arbiter run configs/ollama_qwen35_9b_pointwise.toml
# Hosted judges on free-tier samples: 6 questions for MT-Bench, 30 prompts for HelpSteer2
.venv/bin/arbiter run configs/gemini_flash_lite_reference.toml --groups 6
.venv/bin/arbiter run configs/gemini_flash_lite_single.toml --groups 6
.venv/bin/arbiter run configs/gemini_flash_lite_pointwise.toml --groups 30
.venv/bin/arbiter run configs/groq_gptoss120b_reference.toml --groups 6      # likewise single and pointwise
# Baselines on the score datasets (instant)
.venv/bin/arbiter run configs/baseline_longer.toml --dataset helpsteer2
# Reports
.venv/bin/arbiter report <run_id>
.venv/bin/arbiter modes
.venv/bin/arbiter calibration                 # table and diagrams; or: arbiter calibration <pairwise run_id>
./scripts/stop_ollama.sh
```

Paired mode differences (section 3.1): `.venv/bin/python scripts/paired_mode_diff.py` (reads the result store, no model calls). They are not yet part of `arbiter modes` (section 8).

## 8. Open items carried forward

- **Recalibration:** fit temperature or isotonic scaling on the dev split and report test ECE after it. Also try the swap-combined signal as a calibrated confidence.
- **Larger hosted samples:** the 6-question reference sample can't separate Gemini's and Groq's modes. Week 5's full hosted runs can cover all 30 reference questions over a few days of free quota.
- **Paired mode differences in `arbiter modes`:** move the section 3.1 script into the modes table.
- **Tolerant JSON parsing in a v2 score template:** accept a reply missing only its final brace. This would recover Qwen's 24 failures, and it needs a new template version so v1 results stay as recorded.
- **Confidence for score modes:** the score templates don't ask for one, so calibration covers pairwise verdicts only.
- **Week 5 (panels):** the order-swap signal and the reference mode are both candidates for panel members. Compare a two-order Qwen "panel" with a multi-judge panel.
