# Week 2 results: human-agreement metrics and the cache

**Plan goal:** human-agreement metrics (accuracy, kappa) and the cache.
**Done when:** agreement numbers reproduce on a re-run at zero marginal cost.

**Status: done, on real data.** The full 1,251-case Qwen 3.5 9B run was re-run from the cache: **1,251 of 1,251 verdicts identical, 0 model calls, $0, 0.08 seconds**, and the agreement table matched exactly. Headline: **the free local judge agrees with the experts 80.2% of the time without ties (κ = 0.604), against an expert-expert ceiling of 82.0%.**

Dates: built 2026-10-26; reproduction check on real data 2026-10-27.

---

## 1. Deliverables

| Deliverable | What was built | Where | Evidence | State |
|---|---|---|---|---|
| Accuracy and Cohen's kappa | Vote-level judge-human pairs (every expert vote counts), with-ties (3 classes) and no-ties setups, as in Zheng et al. | `arbiter/metrics/agreement.py` | 14 metric tests (hand-computed kappa, always-A gets κ = 0, ties handling) | Done |
| Human-human ceiling | Expert-expert agreement on the same cases | `arbiter/metrics/agreement.py` | 82.0% / 65.2%, matching the paper's ~81% / ~63% | Done |
| Confidence intervals | Cluster bootstrap by question (2,000 resamples, seed 0, percentile) | `arbiter/metrics/bootstrap.py` | Tests: same seed gives the same interval; grouped resampling | Done |
| Content-hash cache | SHA-256 over schema version, provider identity (incl. Ollama weights digest), template ref and hash, exact system prompt and messages. API errors aren't cached; bad replies and refusals are. | `arbiter/cache.py` | 23 cache and judge tests; 1,348 cached calls | Done |
| Cost accounting | Each verdict stores tokens, cost and *marginal* cost (cache hits are $0) | `arbiter/types.py`, `report.py` | Every report has a cost section | Done |
| Reproducibility check | `arbiter compare RUN_A RUN_B` | `arbiter/orchestrator.py` | Real-data check below | Done |
| Reports and leaderboard | Markdown and JSON per run. The leaderboard compares judges only on identical case sets (full split, and a separate table per sample). | `arbiter/report.py` | `reports/leaderboard_test.md` | Done |

---

## 2. Tasks performed

1. Wrote the agreement metrics at the vote level with both tie setups, and the human-human ceiling.
2. Wrote the cluster bootstrap. Pairs from one question share a prompt, so resampling single pairs would make the intervals too narrow.
3. Built the cache and the `CachedClient` wrapper. Cache and results live in separate SQLite files.
4. Ran the three baselines on the test split to set the bar.
5. Showed reproduction with the fake judge first (`fake-dryrun`: $0.50 simulated cost fresh, then a 100% cache re-run at $0 with 0 differences).
6. Ran the full local Qwen 3.5 9B judge (see [WEEK1_RESULTS.md](WEEK1_RESULTS.md)) and wrote its report.
7. **Reproduced the full Qwen run from the cache** (section 4).
8. Ran both hosted judges live on 50 test cases, and ran the baselines on the same 50, for a same-case comparison.
9. Fixed the leaderboard so it only compares judges on identical case sets, then regenerated it.

---

## 3. Agreement results (test split, 1,251 cases, 95% cluster-bootstrap CIs)

| Judge | Accuracy, no ties | κ, no ties | Accuracy, with ties | κ, with ties | $ / 1k judgments |
|---|---|---|---|---|---:|
| Human vs human (ceiling) | 82.0% [78.2, 86.2] | 0.639 | 65.2% [60.6, 69.7] | 0.461 | n/a |
| **Qwen 3.5 9B, local (Ollama)** | **80.2% [77.5, 83.3]** | **0.604** | **63.1% [59.1, 66.9]** | **0.404** | 0.00 |
| Baseline: prefer longer answer | 70.8% [67.4, 74.2] | 0.417 | 55.2% [51.1, 58.7] | 0.270 | 0.00 |
| Baseline: always A | 50.2% [47.9, 52.7] | 0.000 | 38.8% [36.3, 41.1] | 0.000 | 0.00 |
| Baseline: random | 48.0% [44.5, 51.6] | −0.040 | 33.0% [30.2, 35.9] | 0.000 | 0.00 |

Qwen: 1,783 no-tie pairs, 2,340 with-tie pairs, 1,250 cases scored (1 parse failure excluded). Leaderboard intervals use 1,000 resamples and reports use 2,000, so the last digit can differ (for example 77.3 vs 77.5).

**Hosted judges, 50-case sample.** All rows use the same 50 test cases, so this table can't be compared with the one above:

| Judge | Accuracy, no ties | κ, no ties | Accuracy, with ties |
|---|---|---|---|
| Human vs human on these cases | 98.2% [93.9, 100.0] | 0.964 | 83.8% |
| Qwen 3.5 9B (local) | 93.9% [89.6, 98.3] | 0.878 | 85.1% |
| Gemini 3.5 Flash-Lite | 93.8% [88.4, 98.6] | 0.877 | 85.1% |
| Groq gpt-oss-120b | 88.9% [78.3, 96.1] | 0.777 | 78.7% |
| Prefer longer | 70.7% [56.2, 82.2] | 0.412 | 63.8% |

The three LLM judges can't be told apart at n = 50, but all clearly beat the length baseline. Full-split hosted numbers are a Week 5 deliverable, since the free quotas allow about 160 Groq cases and 500 Gemini requests per day.

**How to read it**
- **The bar is the length baseline, not 50%.** On MT-Bench the stronger models also write longer answers, so "pick the longer one" already reaches 70.8%. Qwen beats it by 9.4 points, and the intervals don't overlap.
- **Qwen is inside the expert-expert interval.** The 82.0% ceiling has an interval of 78.2 to 86.2, and Qwen's 80.2% falls inside it. For context, the MT-Bench paper reports about 85% / 66% for GPT-4 (its handling of order-inconsistent answers differs a little).
- **Kappa tells the same story.** κ = 0.60 is "moderate to substantial" agreement, close to the experts' 0.64.
- **The 50-case preview was optimistic.** It showed 93.9%, but experts agreed with each other 98% on that sample. Reported numbers come from the full split only.

### 3.1 Breakdowns (Qwen, no ties)

| Slice | Pairs | Qwen | Length baseline |
|---|---:|---|---|
| Turn 1 | 889 | 79.2% [75.4, 83.4] | 70.2% |
| Turn 2 | 894 | 81.2% [77.8, 84.9] | 71.5% |
| Math | 181 | 84.0% [74.8, 92.0] | 75.5% |
| STEM | 253 | 83.4% [74.3, 88.8] | 69.8% |
| Coding | 205 | 82.4% [76.9, 88.0] | 79.5% |
| Humanities | 252 | 81.7% [75.1, 87.7] | 70.6% |
| Extraction | 222 | 81.5% [71.5, 90.0] | 64.8% |
| Roleplay | 278 | 80.9% [74.6, 86.7] | 70.0% |
| Reasoning | 162 | 74.7% [60.2, 85.0] | 68.7% |
| Writing | 230 | 71.7% [68.6, 75.8] | 69.1% |

Writing is where the judge adds least over counting characters. Per-category intervals are wide because each category has only 7 test questions.

### 3.2 Label shares and errors (previews of Weeks 3 and 4)

| | A (shown first) | B (shown second) | Tie |
|---|---:|---:|---:|
| Qwen | 55.1% | 41.7% | 3.2% |
| Experts | 38.8% | 38.5% | 22.7% |

Confusion matrix (rows: judge, columns: expert vote):

| | A | B | tie |
|---|---:|---:|---:|
| A | 758 | 217 | 319 |
| B | 136 | 672 | 165 |
| tie | 13 | 13 | 47 |

- **Position lean:** of its wrong no-tie calls, 217 picked A and 136 picked B. The Week 3 order-swap probe will measure this properly.
- **Rarely says tie:** 3% against the experts' 23%. That accounts for most of the gap in the with-ties setup.
- **Overconfident:** mean stated confidence 0.943; 82.6% of verdicts say ≥ 0.95. Confidence still carries some signal:

| Stated confidence | No-tie pairs | Accuracy |
|---|---:|---:|
| ≥ 0.95 | 1,537 | 82.8% |
| 0.90–0.94 | 111 | 74.8% |
| 0.80–0.89 | 107 | 52.3% |
| < 0.80 | 28 | 64.3% |

Week 4 turns this into ECE and a reliability diagram.

---

## 4. Reproducibility: the "done when" check

| | Original run | Cached re-run |
|---|---|---|
| Run | `…-20261026-203811-3c9297-d0ca` | `…-20261027-015212-3c9297-1bc7` |
| Fingerprint | `3c9297c1e07f…` | `3c9297c1e07f…` (same experiment) |
| Model calls | 1,247 fresh | **0** (1,302 cache hits, including repair turns) |
| Marginal cost | $0.00 (local) | **$0.00** |
| Running time | 13,752 s | **0.08 s** |
| Verdicts | n/a | **1,251 / 1,251 identical** (`arbiter compare`: 0 differences) |
| Agreement table | 80.2% / 63.1% | identical (text diff of the report section is empty) |

The earlier fake-judge check showed the cost side directly: $0.50 of simulated spend on the fresh run, then $0.00 on the re-run, with identical verdicts.

**Why it reproduces:** the cache key covers everything that can change a reply, including the Ollama weights digest (a re-pulled model counts as a new experiment). The run fingerprint covers the dataset hash and the judge description, so `--resume` refuses to mix experiments.

---

## 5. Problems found and fixed

| Problem | Fix |
|---|---|
| `list_runs` order was ambiguous within one second, so the leaderboard could pick the wrong "latest" run | Order by `created_at, rowid` |
| Circular import between `cache.py` and `judges/__init__.py` | `ModelClient` imported under `TYPE_CHECKING` |
| Resume test tripped fail-fast | Broken cases moved mid-run in the test |
| The cache must not replay network failures | API errors are never cached; bad replies and refusals are (they are real model behavior) |
| The leaderboard mixed 50-case samples with full-split runs, and took the human ceiling from whichever judge ranked first | Runs are now grouped by their exact case set: one table each for the full split and for each sample, with that table's own ceiling. Samples under 20 cases are left out. Test: `test_leaderboard_keeps_samples_apart` |

---

## 6. Artifacts

| Kind | Path |
|---|---|
| Qwen report | `reports/ollama-qwen35-9b-pairwise-v1-20261026-203811-3c9297-d0ca.md` / `.json` |
| Cached re-run report | `reports/ollama-qwen35-9b-pairwise-v1-20261027-015212-3c9297-1bc7.md` / `.json` |
| Leaderboard | `reports/leaderboard_test.md` |
| Cache | `store/cache.sqlite` (1,348 entries) |

## 7. Reproduce

```bash
./scripts/start_ollama.sh
.venv/bin/arbiter run configs/ollama_qwen35_9b.toml        # cache only: under a second, $0
.venv/bin/arbiter compare ollama-qwen35-9b-pairwise-v1-20261026-203811-3c9297-d0ca <new_run_id>
.venv/bin/arbiter leaderboard --split test
./scripts/stop_ollama.sh
```

## 8. Open items carried forward

- Full-split hosted agreement (Groq, Gemini): Week 5, run over several days of free quota.
- Week 3: the A-lean and tie-avoidance above become the position-bias probe's first targets.
