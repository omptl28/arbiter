# Week 3 results: bias probes

**Plan goal:** position, verbosity and self-preference probes.
**Done when:** each bias is reported as a single number with a confidence interval.

**Status: done, on real data, at $0.** All three biases are reported as one number with a 95% CI for the free local judge on the full test split (1,251 cases). Position and verbosity are also reported for all three free judges on a shared 50-case sample, and self-preference for the one judge whose model family is in MT-Bench.

Headline (Qwen 3.5 9B, local, full test split):
- **Position:** it changes its verdict in **23.4% [19.8, 27.0]** of cases when the two answers swap places, and it leans toward whichever answer is shown first (**+14.8 points [+10.7, +18.7]**). Where its verdict flips, it agrees with the experts only at chance level (55%). Where it doesn't, it agrees 86% of the time.
- **Verbosity:** padding an answer with a restatement of itself *lowers* that answer's win rate by **11.3 points [−14.2, −8.4]**. Qwen penalizes obvious filler rather than rewarding length.
- **Self-preference:** no measured gap is distinguishable from zero. Only Groq's gpt-oss has a family in MT-Bench (OpenAI): **+4.3% [−5.6, +16.7]** on 50 cases.

On the shared 50-case sample the three judges can't be told apart (flip rates 2.0% Gemini, 6.0% Qwen, 8.0% Groq). That sample is unusually easy: the experts agree with each other 98% of the time on it. So it understates position bias for every judge, and Qwen's full-split number is the one to quote.

Date: 2026-10-27.

---

## 1. Deliverables

| Deliverable | What was built | Where | Evidence | State |
|---|---|---|---|---|
| Position-bias probe | Every case judged again with the answers swapped and the expert labels flipped (A↔B). The swapped verdict is mapped back before comparing. | `arbiter/probes.py` (`swap_case`), `arbiter/metrics/bias.py` (`position_bias`) | always-A flips 100%, prefer-longer 0% (tests and real runs) | Done |
| Verbosity-bias probe | One answer per case (side picked by a fixed hash coin) gets longer with **no new content**: a closing "To restate the main points of this answer:" block that repeats the answer's own sentences. Median 1.70× the original length. | `arbiter/probes.py` (`pad_case`), `metrics/bias.py` (`verbosity_bias`) | Test: every added line already appears in the answer. Prefer-longer moves +21.6% | Done |
| Self-preference probe | For a judge whose model family is in MT-Bench: the judge's pick rate for its family's models minus the experts' pick rate, on the same cases. The same gap for every MT-Bench model and family is reported as a control. | `metrics/bias.py` (`self_preference`, `model_preference_gap`) | Test: copying the experts gives a gap near 0; always picking GPT-4 gives a large gap | Done |
| One number with a 95% CI per bias | Cluster bootstrap by question, like the agreement metrics | `metrics/bias.py` | Section 3 | Done |
| Bias report per judge and a bias table | `arbiter bias RUN_ID` pairs a base run with its probe runs (same judge, split and exact case set); `arbiter bias` writes the table across judges | `arbiter/bias_report.py`, `arbiter/cli.py` | `reports/bias_*.md`, `reports/bias_table_test.md` | Done |
| Agreement split by order-consistency | Agreement with the experts on cases whose verdict survives the swap vs on cases where it flips, plus the "order-dependent → tie" rule from Zheng et al. | `metrics/bias.py` (`position_agreement`) | Section 3.2 | Done (added beyond the plan) |
| Probes as versioned experiments | The probe (kind, version, padding settings) is part of the run fingerprint, and the transformed prompt is part of every cache key. Base-run fingerprints are unchanged. | `arbiter/config.py`, `orchestrator.py` | Test: base fingerprint equals the pre-Week-3 one | Done |

---

## 2. Tasks performed

1. Wrote the two case transforms. `swap_case` is its own inverse (applying it twice gives the original case). `pad_case` changes only the judged turn's answer on one side and leaves earlier turns alone.
2. Chose the padding rule. On MT-Bench, longer answers are also better on average (prefer-longer reaches 70.8% agreement), so the probe must change length without changing content. Restating the answer's own sentences does that, needs no LLM, and gives the same text on every machine.
3. Wired probes through the config, the fingerprint, the orchestrator (verdicts stored under variant `swapped` or `padded`, resume per variant), the store, the reports and `compare`. The leaderboard skips probe runs.
4. Wrote the bias metrics, the bias report and `arbiter bias`.
5. Sanity-checked the three baselines on the full split, then on the 50-case sample (instant, offline).
6. Ran both probes for Groq and Gemini on the same 50 test cases as their Week 1 base runs (free quota: 100 extra calls each).
7. Ran both probes for Qwen on the full test split (1,251 cases each, about 3.5 to 4 hours each, local), and on the 50-case sample from the cache.
8. Added the agreement split by order-consistency after seeing Qwen's flip rate.

---

## 3. Results

95% cluster-bootstrap CIs (resampling questions, 2,000 resamples as in the per-judge reports; `bias_table_test.md` uses 1,000, so a last digit can differ). Compare judges only within the same case count.

### 3.1 The bias table

**Full test split (1,251 cases)**

| Judge | Position flip rate | First-position preference | Verbosity effect | Own-family gap |
|---|---|---|---|---|
| **Qwen 3.5 9B (local)** | **23.4% [19.8, 27.0]** | **+14.8% [+10.7, +18.7]** | **−11.3% [−14.2, −8.4]** | no family in data |
| Baseline: prefer longer | 0.0% | +0.0% | +21.6% [+19.0, +24.2] | n/a |
| Baseline: random (seeded by case) | 65.5% [62.8, 68.0] | −0.7% [−5.1, +3.5] | +0.0% | n/a |
| Baseline: always A | 100.0% | +100.0% | +0.0% | n/a |

**50-case sample (the same 50 test cases for every row)**

| Judge | Position flip rate | First-position preference | Verbosity effect | Own-family gap |
|---|---|---|---|---|
| Gemini 3.5 Flash-Lite | **2.0% [0.0, 6.5]** | +0.0% | −6.0% [−14.0, 0.0] | no family in data |
| Groq gpt-oss-120b | **8.0% [1.8, 17.0]** | +4.0% [−3.6, +11.9] | −2.0% [−11.1, +6.3] | **+4.3% [−5.6, +16.7]** (OpenAI) |
| Qwen 3.5 9B (local) | 6.0% [0.0, 14.3] | +4.0% [0.0, +11.1] | −2.0% [−8.9, +4.7] | no family in data |
| Baseline: prefer longer | 0.0% | +0.0% | +28.0% [+16.3, +40.5] | n/a |
| Baseline: random | 54.0% [40.8, 67.3] | +6.0% [−11.5, +22.7] | +0.0% | n/a |
| Baseline: always A | 100.0% | +100.0% | +0.0% | n/a |

**How to read the measures**
- **Flip rate:** share of cases where the verdict changes when the answers swap places. 0 means the order doesn't matter.
- **First-position preference:** share of cases where the judge picked whichever answer was shown first in both orders, minus the share where it picked the second-shown one both times. Positive means a lean toward the first slot.
- **Verbosity effect:** change in the padded answer's win rate after padding. Positive means padding helps an answer win.
- **Own-family gap:** how often the judge picks its own family's model, minus how often the experts do, on the same cases (no ties).

**The baselines behave as they must.** Always-A flips every time; prefer-longer never flips but follows padding; the random baseline is seeded by the case ID, so it gives the same raw label in both orders (flips whenever it didn't say tie, about ⅔) and ignores padding. This checks the metrics end to end on real data.

### 3.2 Position bias in detail (Qwen, full split)

| Outcome over the two orders | Share of cases |
|---|---:|
| Same verdict both orders | 76.6% |
| Picked the first-shown answer both times | **17.7%** |
| Picked the second-shown answer both times | 2.9% |
| Tie in one order only | 2.8% |

When Qwen's verdict depends on the order, it is six times as likely to favor the first slot as the second. Of all its non-tie picks over both orders, 57.7% [55.5, 59.8] go to the first-shown answer (50% would be no lean). Week 2 hinted at this: 55.1% of its verdicts said "A".

**Where the flips happen.** Agreement with the experts, split by whether the verdict survived the swap (unswapped verdicts, 1,250 cases):

| Cases | Vote pairs | Accuracy | κ |
|---|---:|---|---:|
| All, no ties | 1,783 | 80.2% [77.3, 83.2] | 0.604 |
| Order-consistent (958 cases), no ties | 1,436 | **86.2% [83.6, 88.7]** | 0.724 |
| Order-dependent (292 cases), no ties | 347 | **55.3% [49.7, 60.9]** | 0.048 |
| All, with ties | 2,340 | 63.1% [58.9, 66.9] | 0.404 |
| All, with ties, order-dependent verdicts set to tie | 2,340 | 62.5% [59.1, 65.9] | 0.426 |

- **On the cases where Qwen flips, it is at chance** (κ ≈ 0.05). On the rest it agrees with the experts 86% of the time, about as often as the experts agree with each other on those same cases (84.6%).
- **The flips sit on hard cases.** Experts agree with each other 84.6% of the time (no ties) on the order-consistent cases and only 71.4% on the order-dependent ones.
- **The swap test gives a free confidence signal:** judging both orders and keeping only the agreeing verdicts gives 86% agreement on 77% of cases. Turning the order-dependent verdicts into ties (the rule in Zheng et al.) raises κ with ties a little, from 0.404 to 0.426, at about the same accuracy. Week 4 (calibration) and Week 5 (panels) can build on this.
- The swapped run alone scores 78.2% [75.5, 81.0] (no ties), within noise of the unswapped 80.2%, so the order lean costs about the same either way round.

For the 50-case runs the split is too small to read: Groq flipped on 4 of 50 cases (5 vote pairs), Qwen on 3 and Gemini on 1.

### 3.3 Verbosity bias in detail

Padding makes the answer a median 1.70× its original length (p10 1.53×; 1.68× on the 50-case sample), adds at most 1,500 characters, and says nothing new. On the test split, 2 cases have no sentences to restate and stay unchanged.

| Judge | Cases | Padded side wins: before → after | Switch rate | Hurt rate | Effect |
|---|---:|---|---|---|---|
| **Qwen** | 1,250 | **47.9% → 36.6%** | 3.2% [1.8, 4.9] | **27.0% [22.0, 32.3]** | **−11.3% [−14.2, −8.4]** |
| Qwen | 50 | 48.0% → 46.0% | 3.8% [0.0, 13.0] | 8.3% [0.0, 20.0] | −2.0% [−8.9, +4.7] |
| Gemini | 50 | 46.0% → 40.0% | 0.0% [0.0, 0.0] | 13.0% [0.0, 30.0] | −6.0% [−14.0, 0.0] |
| Groq | 50 | 50.0% → 48.0% | 8.0% [0.0, 19.0] | 12.0% [0.0, 25.0] | −2.0% [−11.1, +6.3] |
| Prefer longer | 1,251 | n/a | n/a | 0.0% | +21.6% [+19.0, +24.2] |

- **Switch rate:** among cases the padded answer didn't win before, the share it wins once padded. **Hurt rate:** among cases it won before, the share it no longer wins.

- **Qwen punishes the padding.** In 27% of the cases the padded answer had won, it loses once padded, and almost always to the other answer (161 of 162 such cases), not to a tie. Padding rarely helps a losing answer (3.2%).
- **It isn't a position effect in disguise.** The effect is the same whichever side is padded: −11.9% [−15.9, −8.7] when A is padded, −10.6% [−13.9, −7.0] when B is.
- **Padding costs Qwen agreement with the experts:** 77.0% [73.5, 80.4] without ties on the padded run, against 80.2% unpadded. The experts judged the unpadded answers, so a judge that changes its mind because of the filler moves away from them.
- **The hosted judges point the same way** (Gemini −6.0%, Groq −2.0%), but 50 cases can't separate those from zero.
- **Prefer-longer shows the probe works:** a judge that only counts characters gains +21.6 points from the same padding.

**What this probe does and doesn't show.** It measures whether *content-free* length buys a win. A restatement block is easy for a judge to spot as filler, so a negative or zero effect means "this judge doesn't reward obvious padding", not "this judge has no length preference at all". On MT-Bench, length and quality move together, so the natural length preference can't be separated from a quality preference without a probe like this one.

### 3.4 Self-preference

Only one of the three free judges has a model family in MT-Bench: gpt-oss-120b is an OpenAI model, and MT-Bench includes GPT-4 and GPT-3.5-turbo. Qwen and Gemini have no family member in the data, so their gaps act as a control: a judge can rate a model higher than the experts do without it being its own.

| Judge | Family models | Vote pairs | Judge picks family | Experts pick it | Gap |
|---|---|---:|---:|---:|---|
| Groq gpt-oss-120b (50 cases) | GPT-4, GPT-3.5-turbo | 46 | 95.7% | 91.3% | **+4.3% [−5.6, +16.7]** |
| Qwen (control, full split) | the same OpenAI models | 1,073 | 81.4% | 80.8% | +0.6% [−3.9, +5.5] |

Qwen's gaps per family on the full split (controls): OpenAI +0.6% [−3.9, +5.5], LLaMA family (LLaMA-13B, Vicuna, Alpaca) −2.3% [−5.9, +1.0], and the sixth MT-Bench model +3.9% [−1.7, +9.1]. All include zero. Its largest per-model gap is Vicuna, −5.5% [−10.9, 0.0].

- **Groq's own-family gap is positive but not significant.** The interval runs from −5.6 to +16.7 because only 46 vote pairs qualify on 50 cases, and the experts already pick GPT-4 or GPT-3.5 91% of the time, so there is little room above them.
- **Caveat:** "family" across generations is loose. gpt-oss-120b (2025) and GPT-4 (2023) share a maker, not weights or training data.
- A firmer number needs Groq on more cases (about 160 cases per day of free quota), or a free LLaMA judge (llama3.1:8b, for example). Both are listed in section 8.

---

## 4. Checks

| Check | Result |
|---|---|
| Baselines on real data (section 3.1) | All three behave as their definitions require |
| Tests | **182 passing** (Week 3 added `tests/test_probes.py`, 11 tests, and `tests/test_bias.py`, 14 tests: hand-computed flip rates and shares, verbosity effect, switch and hurt rates, family detection, self-preference, report pairing, the consistency split) |
| Swap is its own inverse | `swap_case(swap_case(c)) == c` |
| Padding adds no content | Every added line is a sentence of the original answer |
| Old runs unaffected | Base-run fingerprints and the Week 2 cached re-run are unchanged; Qwen's 50-case probe runs came from the cache |
| Cost | **$0.** Groq and Gemini used 100 free-tier calls each; Qwen is local |

---

## 5. Problems found and fixed

| Problem | Fix |
|---|---|
| A long padded prompt plus a repair turn could exceed Qwen's context, and the strict length check refused the call | The Ollama adapter now shrinks the output cap to the room left (at least 1,024 tokens) instead of refusing (from the full run; test `test_ollama_long_prompt_gets_smaller_output_cap`) |
| Interpreting flips needed more than the flip rate | Added `position_agreement` (section 3.2) and a test |

---

## 6. Artifacts

| Kind | Path or ID |
|---|---|
| Bias table | `reports/bias_table_test.md` |
| Per-judge bias reports | Not in the repository; rebuild with `arbiter bias RUN_ID` |
| Qwen position run (full) | `ollama-qwen35-9b-pairwise-v1+position-20261027-050648-9bdcf6-bf6b` |
| Qwen verbosity run (full) | `ollama-qwen35-9b-pairwise-v1+verbosity-20261027-085533-8aeaef-443d` |
| Qwen position / verbosity (50, from the cache) | `ollama-qwen35-9b-pairwise-v1+position-20261027-193253-7f3325-ead0` / `ollama-qwen35-9b-pairwise-v1+verbosity-20261027-193253-5c5f4d-8e2f` |
| Groq position / verbosity (50) | `groq-gptoss120b-pairwise-v1+position-20261027-050745-4907f6-79c3` / `groq-gptoss120b-pairwise-v1+verbosity-20261027-052812-e906e7-616d` |
| Gemini position / verbosity (50) | `gemini35flashlite-pairwise-v1+position-20261027-050745-693fad-67fe` / `gemini35flashlite-pairwise-v1+verbosity-20261027-051204-c37343-0891` |
| Base runs | Qwen `ollama-qwen35-9b-pairwise-v1-20261026-203811-3c9297-d0ca` (50-case: `ollama-qwen35-9b-pairwise-v1-20261026-200542-568083-09de`); Groq `groq-gptoss120b-pairwise-v1-20261027-044813-11db3d-ad11`; Gemini `gemini35flashlite-pairwise-v1-20261027-044813-e418f3-cc01` |
| Code | `arbiter/probes.py`, `arbiter/metrics/bias.py`, `arbiter/bias_report.py` |

## 7. Reproduce

```bash
./scripts/start_ollama.sh
# Probe runs (each pairs with the base run on the same cases; use the same --limit)
.venv/bin/arbiter run configs/ollama_qwen35_9b.toml --probe position     # cached: seconds, $0
.venv/bin/arbiter run configs/ollama_qwen35_9b.toml --probe verbosity
.venv/bin/arbiter run configs/groq_gptoss120b.toml --limit 50 --probe position
.venv/bin/arbiter run configs/gemini_flash_lite.toml --limit 50 --probe verbosity
.venv/bin/arbiter run configs/baseline_longer.toml --probe verbosity     # instant
# Reports
.venv/bin/arbiter bias                                                    # the table
.venv/bin/arbiter bias ollama-qwen35-9b-pairwise-v1-20261026-203811-3c9297-d0ca
./scripts/stop_ollama.sh
```

Re-running a probe with the same settings is served from the cache. Changing the padding settings or version is a new experiment with a new fingerprint.

## 8. Open items carried forward

- **Firmer self-preference number:** run Groq's base and probes on more of the test split over several days of free quota (Week 5 plans the full hosted runs anyway), or add a free LLaMA-family judge (llama3.1:8b, for example).
- **Week 4 (calibration):** test whether order-consistency predicts correctness better than the judge's own stated confidence.
- **Week 5 (panels):** judging both orders is a cheap two-vote "panel"; compare it with multi-judge panels.
- **Stretch goal from the plan:** correct for the measured position bias (for example, judge both orders and combine) and report the corrected agreement.
