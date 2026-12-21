# Week 5 results: judge panel, cost accounting

**Plan goal:** judge panel, cost accounting, a second and a local judge.
**Done when:** panel-vs-single and cost-quality numbers recorded.

**Status: done, on real data, at $0.** Three free judges were combined into panels and tested against the best single judge on the same 180 MT-Bench test cases, with paired 95% confidence intervals:
- Gemini 3.5 Flash-Lite and gpt-oss-120b on Groq (hosted, free tiers).
- Qwen 3.5 9B (local).

Every judge has a cost figure: tokens per judgment, the list-price equivalent per 1,000 judgments, recorded spend (still $0), latency and throughput. A cost-quality chart puts them side by side.

Headlines (MT-Bench expert votes, test split, 180 cases):
- **The three-judge panel does not beat the best single judge.**
  - Majority vote matches 76.7% [71.2, 81.8] of expert votes (ties included). Gemini alone matches 77.9% [73.1, 82.4].
  - The paired difference is **−1.2 points [−3.1, +0.6]** with ties, and **+0.0 [−2.3, +2.3]** on the votes where the expert picked a side.
  - The panel costs **1.2× the list price** of Gemini alone ($1.53 vs $1.27 per 1,000 judgments) and makes **3× the calls**.
- **Two-judge panels are worse than their best member** (−1.5 to −5.3 points with ties). With two members, every disagreement becomes a tie, and the experts rarely call those cases a tie.
- **The panel is insurance, not an upgrade.** It is never clearly worse than any of its members. Against each member: −1.2 vs Gemini, +0.9 vs Qwen, +2.9 [−0.3, +6.5] vs Groq. It lands near the best judge without anyone having to know in advance which judge that is.
- **Agreement between judges is a useful trust signal.**
  - All three agree on 75.6% of cases, and those verdicts match **85.5% [80.9, 89.7]** of expert votes. On the other 24.4% they match only **46.8% [34.2, 58.8]**.
  - Sending the split cases to a human keeps 85.5% agreement on three quarters of the work. That matches Gemini filtering by its own confidence (85.3%) and beats Groq's (81.5%) and Qwen's (81.8%).
- **Cost:**
  - Groq: list-price equivalent **$0.26** per 1,000 judgments, p50 latency 0.9 s.
  - Gemini: **$1.27**, 1.5 s on 2026-10-27 but 20 s on 2026-10-29 (provider retries).
  - Qwen: **$0** in tokens, 9 s per call on an Apple M4 laptop.
  - Spend recorded over every run in the project: **$0.00**. At list price, the same hosted calls would have cost $0.64.

Date: 2026-10-29.

---

## 1. Deliverables

| Deliverable | What was built | Where | Evidence | State |
|---|---|---|---|---|
| Judge panel | Majority vote (no strict majority → tie), confidence-weighted vote, a judge with itself in both answer orders, and the mean of scores for score modes. A panel verdict's confidence is the share of members that agree | `arbiter/metrics/panel.py` | `tests/test_panel.py` (voting rules by hand, 7 label patterns) | Done |
| Panel vs best single judge | Paired difference on identical (case, expert vote) rows, cluster bootstrap over questions. Two scorings: with ties, and expert-decided (a judge tie counts as a miss) | `metrics/panel.py` (`paired_difference`), `arbiter/panel_report.py` | Section 3.1; identical judges differ by exactly 0 (test) | Done |
| Cost accounting | Tokens and list-price equivalent per 1,000 judgments, recorded spend (checked $0), p50/p95 latency of fresh calls, throughput. A panel costs the sum of its members and takes as long as its slowest one | `arbiter/costs.py`, `arbiter/pricing.py` (`LIST_PRICES`, separate from the paid-call lock) | Section 3.4; test that the free clients still bill as free | Done |
| Cost-quality chart | Agreement (with CI bars) against list price per 1,000 judgments, singles and panels, light and dark mode, tooltips | `arbiter/plots.py` (`frontier_svg`) | `reports/frontier_test.svg`; checked by eye | Done |
| `arbiter panel` | One command: panel table, paired differences, unanimity, both-orders panels, score panels, cost table, chart. No model calls | `arbiter/cli.py` | `reports/panel_test.md` / `.json` | Done |
| A second and a local judge | Already live since Week 1: Groq gpt-oss-120b and Gemini Flash-Lite (hosted, free), Qwen 3.5 9B (local). This week all three run on a shared 180-case sample | `configs/` | 180 / 180 valid verdicts each | Done (a second *local* judge needs a model download; see section 8) |

---

## 2. Tasks performed

1. Extended the two hosted judges from 50 to 180 test cases (`--limit 180`, a superset of the earlier 50, which came from the cache): 130 new calls each, within one day's free quota. Qwen already covered the whole test split.
2. Looked up the paid list prices of the two hosted models (read-only). Added them as a separate table that only the cost report reads.
3. Wrote the panel rules, paired comparisons, unanimity analysis, cost and latency accounting, the panel report and the cost-quality chart, plus `arbiter panel` and 16 tests.
4. Ran the report. Checked the panel against each member, and checked judge agreement as a filter for human review (`scripts/panel_extras.py`).

---

## 3. Results

95% cluster-bootstrap CIs, resampling questions (prompts for HelpSteer2), 2,000 resamples. Test split only.

### 3.1 Panel vs single judges (180 cases, 339 expert votes)

The experts agree with each other on 78.5% [69.9, 86.5] of these votes with ties (89.6% without).

| Judge or panel | Agreement, with ties | Expert-decided | κ (with ties) | Judge ties | Calls per case | List price / 1k judgments | p50 / p95 latency |
|---|---|---|---|---:|---:|---:|---|
| **Gemini 3.5 Flash-Lite** | **77.9% [73.1, 82.4]** | 88.0% [83.0, 92.3] | 0.629 | 8.9% | 1 | $1.27 | 17.3 s / 39.1 s¹ |
| Qwen 3.5 9B (local) | 75.8% [70.3, 80.8] | 88.0% [82.6, 92.6] | 0.583 | 6.1% | 1 | $0 | 9.2 s / 19.7 s |
| gpt-oss-120b (Groq) | 73.7% [67.1, 79.6] | 85.9% [79.8, 91.2] | 0.544 | 3.9% | 1 | $0.26 | 0.9 s / 2.3 s |
| **Panel of all three (majority)** | 76.7% [71.2, 81.8] | 88.0% [82.9, 92.4] | 0.604 | 7.8% | 3 | $1.53 | 18.2 s / 49.6 s |
| Panel of all three (confidence-weighted) | 76.1% [70.6, 81.3] | 88.0% [82.9, 92.4] | 0.593 | 7.2% | 3 | $1.53 | 18.2 s / 49.6 s |
| Gemini + Qwen | 76.4% [70.1, 82.0] | 82.3% [74.9, 88.3] | 0.621 | 21.1% | 2 | $1.27 | 18.2 s / 49.6 s |
| Gemini + Groq | 74.0% [67.9, 79.9] | 81.6% [74.1, 87.9] | 0.577 | 17.2% | 2 | $1.53 | 17.3 s / 39.1 s |
| Groq + Qwen | 72.6% [65.4, 79.3] | 79.5% [71.5, 86.8] | 0.556 | 21.7% | 2 | $0.26 | 9.2 s / 19.7 s |

- **With ties:** share of all expert votes the verdict matches (tie must equal tie).
- **Expert-decided:** share of the votes where the expert picked a side; a judge tie counts as a miss. Both scorings use the same rows for every judge, so differences can be paired. (The Week 2 "no ties" setup also drops each judge's own ties, so it scores each judge on different rows.)
- ¹ Gemini's latency mixes 45 calls from 2026-10-27 (p50 1.5 s) with 130 from 2026-10-29 (p50 20 s), when its API was slow and the client waited through retries.

**Paired differences: each panel minus the best single judge (Gemini, chosen on these same cases)**

| Panel | With ties | Expert-decided |
|---|---|---|
| All three, majority | **−1.2 [−3.1, +0.6]** | **+0.0 [−2.3, +2.3]** |
| All three, confidence-weighted | −1.8 [−4.1, +0.3] | +0.0 [−2.3, +2.3] |
| Gemini + Qwen | −1.5 [−5.9, +2.2] | −5.7 [−9.9, −2.3] |
| Gemini + Groq | −3.8 [−7.9, −0.3] | −6.4 [−11.5, −2.4] |
| Groq + Qwen | −5.3 [−11.2, 0.0] | −8.5 [−14.8, −3.0] |

**The three-judge panel against each of its members** (paired, with ties / expert-decided): vs Gemini −1.2 [−3.1, +0.6] / +0.0; vs Qwen +0.9 [−1.9, +4.2] / +0.0 [−3.0, +2.8]; vs Groq +2.9 [−0.3, +6.5] / +2.1 [−1.4, +6.2].

- **No panel beats the best single judge.** The three-judge panel is within noise of Gemini, and it costs 1.2× the list price and 3× the calls. The plan's test, "a panel earns its place only if the numbers say so", says it doesn't earn its place for accuracy.
- **That bar flatters the single judge.** Gemini was picked as "best" after seeing these results. Picked in advance, any single judge might have been Groq, which the panel beats by about 3 points (the interval just includes zero). The panel is never clearly worse than any member, so it protects against choosing the wrong judge.
- **Two-judge panels lose because of ties.** With two members, a disagreement becomes a tie: 17–22% of cases, against 4–9% for one judge. Most of those cases have an expert who picked a side, so expert-decided accuracy drops 6–9 points.
- **Weighting votes by stated confidence doesn't help.** The judges all say ≥ 0.9 on nearly everything (Week 4), so the weights barely differ.
- These judges mostly fail on the same cases. All three agree on 75.6% of cases, so the panel can't do much better than its best member. Independent errors are what make majority voting pay off.

### 3.2 When the judges agree: a filter for human review

| Keep these cases (send the rest to a human) | Cases kept | Agreement, with ties | Expert-decided |
|---|---:|---|---|
| All three judges agree | 136 of 180 (75.6%) | **85.5% [80.9, 89.7]** | 95.7% |
| The judges split | 44 (24.4%) | 46.8% [34.2, 58.8] | |
| Gemini's 136 most confident verdicts | 136 | 85.3% [80.1, 90.3] | 91.9% |
| Qwen's 136 most confident | 136 | 81.8% [75.7, 87.2] | 93.9% |
| Groq's 136 most confident | 136 | 81.5% [74.7, 87.1] | 89.3% |
| Qwen, order-consistent (Week 3 swap) | 143 | 80.5% [74.7, 85.8] | 91.3% |

The share of judges that agree, used as a confidence score, has AUROC 0.692 (0.5 = no signal).

- **This is where a panel pays off.** It doesn't make verdicts more accurate, but it says which ones to trust. Where the three agree, they match the experts more often than the experts match each other across the whole sample (78.5%), though the cases they agree on are also easier ones.
- Gemini's own confidence picks out a set almost as good (85.3% vs 85.5%) for one call instead of three. For Groq and Qwen, whose stated confidence ranks their verdicts poorly (Week 4), asking two more judges is the better filter.
- These rows keep different subsets, so they are compared side by side, not as paired differences.

### 3.3 One judge in both answer orders

From the Week 3 swap probe: agree in both orders → that verdict, otherwise tie. It costs two calls per case.

| Judge | Cases | One order, with ties | Both orders | Difference, with ties | Difference, expert-decided |
|---|---:|---|---|---|---|
| Qwen | 1,250 | 63.1% [58.9, 66.9] | 62.5% [59.1, 65.9] | −0.6 [−3.1, +2.4] | **−10.6 [−13.1, −8.3]** |
| Groq | 50 | 78.7% | 78.7% | +0.0 [−3.2, +3.1] | −1.2 [−4.3, 0.0] |
| Gemini | 50 | 85.1% | 85.1% | +0.0 | +0.0 |

Turning Qwen's order-dependent verdicts into ties (the rule in Zheng et al.) leaves agreement with ties where it was. It costs 10.6 points on the votes where the expert picked a side. As a filter it is useful (section 3.2); as a replacement verdict it isn't.

### 3.4 Score panels (mean of the judges' scores)

**HelpSteer2 rubric, 60 responses** (Spearman ρ with the human rating):

| Criterion | Gemini | Groq | Qwen | Mean of the three | Mean − best single |
|---|---|---|---|---|---|
| Helpfulness | 0.431 | 0.458 | 0.406 | **0.484** | +0.026 [−0.096, +0.116] |
| Correctness | 0.523 | 0.170 | 0.462 | 0.448 | −0.075 [−0.204, +0.036] |
| Coherence | 0.612 | 0.507 | 0.491 | 0.585 | −0.027 [−0.183, +0.164] |
| Complexity | 0.154 | 0.163 | 0.134 | 0.218 | +0.055 [−0.172, +0.264] |
| Verbosity | 0.496 | 0.677 | 0.463 | 0.671 | −0.006 [−0.080, +0.066] |

**MT-Bench, 72 answers, 134 pairs** (mean score per answer turned into a pairwise verdict; agreement with ties):

| Mode | Gemini | Groq | Qwen | Mean of the three | Mean − best single |
|---|---|---|---|---|---|
| Single answer (1–10) | 65.8% | 59.3% | 49.4% | 61.0% | **−4.8 [−8.9, −1.7]** (vs Gemini) |
| Reference-based (1–10) | 61.5% | 71.0% | 66.7% | 64.5% | −6.5 [−18.4, +6.7] (vs Groq) |

- Averaging scores never clearly helps, and on MT-Bench single-answer grading it is clearly worse than Gemini alone: a weaker member (Qwen, 49.4%) drags the mean down.
- On HelpSteer2 the mean lands near the best judge on every criterion, which judge that is changes from criterion to criterion, and it never falls far below. That is the same insurance pattern as in section 3.1.

### 3.5 Cost and speed

| Judge | Tokens per judgment (in / out) | List price per 1k judgments | p50 / p95 latency | Measured throughput | Free-tier daily cap |
|---|---|---:|---|---|---|
| gpt-oss-120b (Groq) | 1,061 / 165 | **$0.26** | 0.9 s / 2.4 s | 4.0 per min (capped at 4 requests/min by the 8,000 tokens/min limit) | ~160 judgments (200K tokens) |
| Gemini 3.5 Flash-Lite | 1,088 / 394 | **$1.27** | 1.5 s / 3.4 s on 10-27; 20 s / 46 s on 10-29 | 11.2 per min on 10-27; 4.7 per min on 10-29 | 500 requests |
| Qwen 3.5 9B (local) | 1,133 / 139 | **$0** | 9.0 s / 19.7 s | 5.2 per min (one at a time) | none (about 7,500 per day) |
| Panel of all three | sum | $1.53 | slowest member | slowest member | Groq's |

List prices as of 2026-10-29: Gemini $0.30 in / $2.50 out per million tokens (Google's pricing page, paid Standard tier). gpt-oss-120b on Groq $0.15 / $0.60, as listed by third-party trackers; Groq's own page didn't show the 120B row when fetched. Output tokens include reasoning and thinking tokens, which both providers bill as output.

**Cost accounting over every judge call in the store:**

| Judge | Runs | Fresh calls | Input tokens | Output tokens | Recorded spend | List-price equivalent |
|---|---:|---:|---:|---:|---:|---:|
| Gemini 3.5 Flash-Lite | 8 | 483 | 465,919 | 154,182 | **$0.00** | $0.53 |
| gpt-oss-120b (Groq) | 8 | 483 | 450,058 | 73,606 | **$0.00** | $0.11 |
| Qwen 3.5 9B (local) | 15 | 5,478 | 5,824,745 | 699,636 | **$0.00** | $0 |

- **Thinking tokens make Gemini 5× the price of Groq** at a similar prompt size: 394 output tokens per judgment against 165, and a 4× higher output rate.
- **Qwen is the cost winner if time is free.** It is within noise of Gemini on agreement (−2.1 [−5.8, +1.1]) at $0, but a full 1,251-case run takes about 4 hours on the laptop.
- At list price, the whole Week 1–5 project would have cost about $0.64 in hosted calls. The cache means re-running any of it costs nothing.

![Agreement vs cost](../../reports/frontier_test.svg)

---

## 4. Checks

| Check | Result |
|---|---|
| Tests | **227 passing** (Week 5 added `tests/test_panel.py`, 16 tests: majority and confidence votes by hand, agreement share as panel confidence, missing members skipped, both-orders rule, accuracy and paired differences by hand, identical judges differ by exactly 0, a judge tie never matches an expert-decided vote, unanimity, list prices separate from the free-only lock, per-judgment cost and latency, the panel report end to end on a temporary store, the chart SVG well-formed and escaped) |
| Hosted runs | Gemini and Groq 180 / 180 valid each; the first 50 came from the cache (Gemini 54 cache hits including 4 repair turns, Groq 50) |
| Free-only lock | List prices live in a separate table the lock never reads; free clients still report `billing = "free"`; no config sets `allow_paid = true`; recorded spend $0.00 everywhere |
| Chart | Well-formed SVG, light and dark mode, tooltips; label collisions fixed and checked by eye |
| Cost | **$0.** About 130 Groq calls (~160K of 200K daily tokens) and 130 Gemini calls (of 500); Ollama wasn't needed |

---

## 5. Problems found and fixed

| Problem | Fix |
|---|---|
| Panels tie more often than single judges, so the Week 2 "no ties" setup would score each on different, easier votes | Added the expert-decided scoring (judge tie = miss) so every comparison is paired on identical rows |
| The hosted single-answer runs were on the gold-answer question set, so the single-answer score panel found no shared answers | Score panels pool both MT-Bench score sets for `single@v1` (answer ids are the same in both) |
| Chart labels ran into a neighbouring point's CI bar | A label moves to the left of its point when something sits in its way on the right |
| Gemini slowed to 15–45 s a call partway through the run (API retries) | No change needed: the client's retry and backoff handled it, and every case finished. Latency is reported per date |

---

## 6. Artifacts

| Kind | Path or ID |
|---|---|
| Panel report | `reports/panel_test.md` / `.json` |
| Cost-quality chart | `reports/frontier_test.svg` |
| Gemini 180-case run | `gemini35flashlite-pairwise-v1-20261029-162057-a4e146-6a19` (report `reports/<id>.md`) |
| Groq 180-case run | `groq-gptoss120b-pairwise-v1-20261029-162057-53010a-0957` |
| Qwen (full split, and both orders) | `ollama-qwen35-9b-pairwise-v1-20261026-203811-3c9297-d0ca`; swap `ollama-qwen35-9b-pairwise-v1+position-20261027-050648-9bdcf6-bf6b` |
| Extra checks | `scripts/panel_extras.py` (panel vs each member, selective judging) |
| Code | `arbiter/metrics/panel.py`, `arbiter/costs.py`, `arbiter/panel_report.py`, `arbiter/pricing.py` (`LIST_PRICES`), `arbiter/plots.py` (`frontier_svg`) |

## 7. Reproduce

```bash
# Hosted judges on the shared sample (the first 50 cases come from the cache; ~130 new calls each, free)
.venv/bin/arbiter run configs/gemini_flash_lite.toml --limit 180
.venv/bin/arbiter run configs/groq_gptoss120b.toml --limit 180
# Panel, costs, chart (no model calls; seconds)
.venv/bin/arbiter panel
.venv/bin/python scripts/panel_extras.py
```

Re-running either `arbiter run` command is served entirely from the cache.

## 8. Open items carried forward

- **Larger shared sample.** 180 cases give intervals of about ±5 points per judge and ±2–4 on paired differences. All 1,251 test cases would take about 7 more days of Groq's free quota (Gemini about 2).
- **A second local judge.** A different model family would give a panel with more independent errors, which is what majority voting needs. llama3.1:8b (a 4.9 GB download) is one option.
- **Choose the "best single judge" on dev.** The bar here is picked on the test cases, which flatters it. The hosted judges have no dev-split runs yet (dev is 563 cases).
- **Week 6:** the dashboard should show the panel table, the cost-quality chart and the review-routing numbers (section 3.2). The full benchmark run covers whatever free quota allows.
- Carried from Week 4: recalibration on dev, paired differences inside `arbiter modes`, and a v2 score template with tolerant JSON.
