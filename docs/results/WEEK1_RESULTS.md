# Week 1 results: judge adapters, pairwise mode, MT-Bench loader

**Plan goal:** judge adapter interface, one hosted judge, pairwise mode, MT-Bench loader.
**Done when:** pairwise verdicts run end to end on labeled data, with tests.

**Status: done, every deliverable met.**
- Pairwise verdicts ran end to end on all 1,251 test cases of the MT-Bench human-judgment data: local Qwen 3.5 9B judge, 1,250 scored, $0.
- Both hosted judges ran live on a 50-case sample: Groq gpt-oss-120b and Gemini 3.5 Flash-Lite, 50 of 50 valid each, $0.
- 157 tests pass.

Dates: built and run locally 2026-10-26; hosted runs 2026-10-27.

---

## 1. Deliverables

| Deliverable | What was built | Where | Evidence | State |
|---|---|---|---|---|
| Judge adapter interface | `ModelClient` protocol (provider, model, `billing`, `identity()`, `complete()`) and `Judge` protocol (`judge(case) → Verdict`, `describe()`). `build_client` / `build_judge` pick the adapter from config and enforce the free-only lock first. | `arbiter/judges/base.py`, `arbiter/judges/__init__.py` | One interface serves 4 adapters (Groq, Gemini, Ollama, fake) and 3 baselines | Done |
| One hosted judge | **Groq gpt-oss-120b** (main) and **Gemini 3.5 Flash-Lite** (second), both on free plans only: key-only auth, pinned endpoints, free-model allowlists, rate limiting, daily-quota stop, paid-plan tripwire (Groq). | `arbiter/judges/groq_client.py`, `gemini_client.py`, `ratelimit.py`, `keys.py` | 24 Groq tests (real SDK, simulated network); Gemini tests in `test_free_providers.py`; 12 key-format tests; **live: 50/50 valid on each**, Groq's responses confirmed free-plan limits | Done |
| Pairwise mode | Versioned template `pairwise@v1` (hash `d94eefbe027e`, locked), single- and multi-turn prompts, JSON verdict (`rationale`, `verdict` A/B/tie, `confidence`). Strict parser; a bad reply gets up to 2 repair turns, then is logged as a parse failure, never guessed. | `arbiter/templates/`, `arbiter/parsing.py`, `arbiter/judges/llm_judge.py` | 25 template/parser tests; live: 96.0% valid on the first try, 99.9% after repair | Done |
| MT-Bench loader | Downloads the human-judgment set, checks its SHA-256, groups 3,355 votes into 1,814 comparisons, fixes a hash-based presentation order, and splits by question into dev and test. | `arbiter/data/mtbench.py` | 12 loader tests + 3 real-data tests; human-human agreement matches the paper | Done |
| End to end on labeled data | Orchestrator (thread pool, resumable, fail-fast, quota stop), SQLite result store, reports, CLI. | `arbiter/orchestrator.py`, `store.py`, `report.py`, `cli.py` | Full 1,251-case run, below | Done |
| Tests | 157 tests, ~2 s, no network or key needed | `tests/` | `.venv/bin/pytest` → 157 passed | Done |

Also built (beyond the plan, needed for "free only"): a local judge through Ollama (`arbiter/judges/ollama_client.py`), refusing anything not on `localhost` and any Ollama cloud model.

---

## 2. Tasks performed

1. **Chose the build order**: types and hashing → data → templates → parser → adapters → judge → cache → store → orchestrator → metrics → reports → CLI.
2. **Data.** Fetched `lmsys/mt_bench_human_judgments` (CC-BY-4.0, Zheng et al. 2023), 739 KB, SHA-256 `4877bc46…`. Built 1,814 cases.
3. **Adapter interface**, first built against a paid hosted API. Then the project's cost rule, **everything free, no charge ever**, ruled paid APIs out; that adapter was later removed, and `allow_paid = false` stays as a lock.
4. **Free hosted judges.** Researched free tiers, then built Gemini (AI Studio free tier) and Groq (Free plan) adapters with the safety checks in section 5. Corrected Gemini Flash's limits after the 20/day cap turned up: Flash-Lite (15/min, 500/day) became the main Gemini judge.
5. **Local judge.** Installed Ollama 0.40.11 (official release, SHA-256 verified, bound to 127.0.0.1) and pulled `qwen3.5:9b` (7.6 GB).
6. **Smoke and sample runs.** 5 cases, then 50 cases: 50/50 parsed.
7. **Full test-split run** with Qwen 3.5 9B: 1,251 cases, resumed once (section 4).
8. **Hosted smoke test** (Groq + Gemini, 5 cases each): 5/5 valid each. Added a key-format check, so a key in the wrong slot is caught before a run starts.
9. **Live 50-case checks** on both hosted judges, run in parallel (separate quotas), on the same 50 test cases as the earlier Qwen sample and the baselines.
10. **Fixed the leaderboard** so a 50-case sample is never ranked against full-split runs (section 4).

---

## 3. Results

### 3.1 The data pipeline

| Item | Value |
|---|---|
| Source | `lmsys/mt_bench_human_judgments`, `human` split, CC-BY-4.0 |
| Questions / models | 80 questions (8 categories × 10), 6 models |
| Votes → comparisons | 3,355 expert votes → 1,814 (question, turn, model pair) cases |
| Split (by question, stratified by category) | test 1,251 cases (56 questions), dev 563 (24 questions) |
| Human labels | A 1,263, B 1,312, tie 780 |
| Votes per case | 1: 853, 2: 561, 3: 271, 4+: 129 |
| Dataset fingerprint | `12b98b68d3bb…` |

**Validation:** expert-expert agreement on the test split is **82.0% [78.2, 86.2]** without ties and **65.2% [60.6, 69.7]** with ties. The MT-Bench paper reports about 81% and 63%. A loader that mixed up A and B, or grouped votes wrongly, would miss these numbers.

**Sanity baselines** (test split, no ties): always pick A 50.2% (κ = 0.000), random 48.0% (κ = −0.04). Both sit at chance, which shows the presentation order isn't leaking the answer.

### 3.2 End-to-end run (pairwise verdicts on labeled data)

Run `ollama-qwen35-9b-pairwise-v1-20261026-203811-3c9297-d0ca` · judge `ollama:qwen3.5:9b` · template `pairwise@v1` · test split.

| Measure | Result |
|---|---|
| Cases judged | 1,251 of 1,251 |
| Valid on first try | 1,201 (96.0%) |
| Valid after one repair turn | 49 (3.9%) |
| Parse failures (excluded, not guessed) | 1 (0.08%), `mtb:q138:t2:gpt-3.5-turbo\|vicuna-13b-v1.2` |
| API errors at the end | 0 |
| Cost | **$0.00** |
| Tokens | 1.41M in, 173K out; ~1,040 in / ~113 out per first-try case |
| Latency per fresh call | p50 9.05 s, p95 19.65 s |
| Running time | 13,752 s (3.8 h) |
| Judge label shares | A 55.1%, B 41.7%, tie 3.2% (experts: 38.8 / 38.5 / 22.7) |

Agreement with the experts is a Week 2 metric and is reported in [WEEK2_RESULTS.md](WEEK2_RESULTS.md). Headline: **80.2% without ties** against the 82.0% expert ceiling.

### 3.3 Hosted judges (live, 50 test cases, 2026-10-27)

All rows judge the **same 50 test cases**: the hash-ordered sample that `--limit 50` always picks.

| Judge | Valid | Repairs needed | Accuracy, no ties | κ, no ties | Accuracy, with ties | p50 latency | Cost |
|---|---:|---:|---|---|---|---:|---:|
| Gemini 3.5 Flash-Lite (free tier) | 50/50 | 4 | 93.8% [88.4, 98.6] | 0.877 | 85.1% | 1.5 s | $0 |
| Qwen 3.5 9B, local (same 50 cases) | 50/50 | 1 | 93.9% [89.6, 98.3] | 0.878 | 85.1% | 8.4 s | $0 |
| Groq gpt-oss-120b (free plan) | 50/50 | 0 | 88.9% [78.3, 96.1] | 0.777 | 78.7% | 0.8 s | $0 |
| Baseline: prefer longer | 50/50 | n/a | 70.7% [56.2, 82.2] | 0.412 | 63.8% | n/a | $0 |
| Human vs human on these cases | n/a | n/a | 98.2% [93.9, 100.0] | 0.964 | 83.8% | n/a | n/a |

**How to read it**
- **All three LLM judges work end to end, live, for free,** and all beat the length baseline on the same cases.
- **They largely agree with each other:** Qwen and Gemini gave the same verdict on 46/50 cases, Gemini and Groq on 45/50, Qwen and Groq on 43/50.
- **Don't rank them on this sample.** The intervals overlap heavily: Groq's 88.9% [78.3, 96.1] can't be told apart from the others. These 50 cases are also easier than the full split (experts agree 98% here, 82% overall). Proper comparisons need the same full or large case set, which is a Week 5 deliverable.
- **Tokens per case:** Gemini ~1,140 in / ~335 out; Groq ~1,060 in / ~163 out. That's ~1,220 tokens per Groq case, so about 160 cases per day fit in the free plan's 200,000 tokens/day.
- **Free-plan safety checks held:** Groq's rate-limit headers showed free-plan limits on every response (no tripwire); Gemini's daily quota had used ~55 of 500 requests.


---

## 4. Problems found and fixed

| Problem | Effect | Fix |
|---|---|---|
| Run IDs collided within the same second | Two runs could overwrite each other | Random 4-hex suffix on every run ID |
| Missing key surfaced as a raw SDK `TypeError` | Every case would fail | Readable `JudgeCallError`; fail-fast after 5 failed calls; preflight check before a run exists |
| Cancelled futures after a quota stop were recorded as errors | Wrong error counts | Skip cancelled futures; those cases stay open for `--resume` |
| Gemini Flash limiter set above the real free limit | Daily quota gone in 20 calls | Limiter at 4/min; Flash-Lite became the main Gemini judge |
| Ollama defaults to a 4,096-token context and truncates silently | Judge would grade cut-off answers | `num_ctx = 10240`, pre-send length check, truncation check on every reply |
| A repair prompt carrying a runaway 2,048-token reply failed the strict length check | 1 case errored instead of being judged | Output cap shrinks to the room left (at least 1,024 tokens) instead of refusing; same run resumed, the case ended as a parse failure |
| A key in the wrong `.env` slot was only noticed when the provider rejected it | Wasted calls | New `arbiter/judges/keys.py`: `doctor` and every run's preflight flag it first, without printing the key |
| `--resume` of a `--limit 5` run without `--limit 5` was refused | Confusing at first | Working as designed: the sample size is part of the run's fingerprint, so a resume can't silently change the experiment. Resume with the same `--limit`. |
| The leaderboard ranked 50-case samples alongside full 1,251-case runs, and took the human ceiling from whichever judge ranked first | Gemini's 93.8% on an easy sample sat above Qwen's 80.2% on the full split, an unfair comparison | `leaderboard()` now groups runs by their exact case set: one table for the full split and one per sample, each with its own ceiling. Smoke tests under 20 cases are left out. New test `test_leaderboard_keeps_samples_apart`. |

---

## 5. How "free" is enforced (part of the adapter work)

- **Free-only lock:** every client declares `billing`; `build_judge` refuses a paid client unless the config sets `allow_paid = true`. No shipped config does, and a test checks this.
- **Groq:** reads only `GROQ_API_KEY`, address pinned to `api.groq.com`, gpt-oss models only, no `service_tier`, request size checked against the free 8,000 tokens/minute limit before sending, and the rate-limit headers are checked on **every** response. Paid-plan limits stop the run at once.
- **Gemini:** reads only `GEMINI_API_KEY` (never `GOOGLE_API_KEY`), never Vertex AI, free-tier models only, daily-quota errors stop the run cleanly.
- **Ollama:** `localhost` only, cloud tags refused, cost recorded as $0.
- **To keep it free:** never add billing in Google AI Studio and never upgrade Groq.

---

## 6. Artifacts

| Kind | Path |
|---|---|
| Full-run report | `reports/ollama-qwen35-9b-pairwise-v1-20261026-203811-3c9297-d0ca.md` (and `.json`) |
| Baseline reports | `reports/baseline-{longer,always-a,random}-20261026-051548-*.md` |
| Leaderboard | `reports/leaderboard_test.md` |
| Results / cache | `store/results.sqlite`, `store/cache.sqlite` |
| Hosted 50-case reports | `reports/groq-gptoss120b-pairwise-v1-20261027-044813-11db3d-ad11.md`, `reports/gemini35flashlite-pairwise-v1-20261027-044813-e418f3-cc01.md` |
| Qwen 50-case report (same cases) | `reports/ollama-qwen35-9b-pairwise-v1-20261026-200542-568083-09de.md` |
| Run logs | `store/ollama_full_run.log`, `store/groq_50.log`, `store/gemini_50.log` |
| Configs | `configs/ollama_qwen35_9b.toml`, `configs/groq_gptoss120b.toml`, `configs/gemini_flash_lite.toml` |

## 7. Reproduce

```bash
.venv/bin/arbiter data fetch
.venv/bin/pytest
./scripts/start_ollama.sh
.venv/bin/arbiter run configs/ollama_qwen35_9b.toml      # served from cache in under a second
./scripts/stop_ollama.sh
```

Hosted judges (each run is free; it stops cleanly if a daily quota runs out):

```bash
.venv/bin/arbiter doctor                                          # keys and lock, no model calls
.venv/bin/arbiter run configs/groq_gptoss120b.toml --limit 50     # ~11 min at 4 requests/min
.venv/bin/arbiter run configs/gemini_flash_lite.toml --limit 50   # ~4 min
```

## 8. Open items carried forward

None for Week 1. Full-split hosted runs (Groq ~8 days and Gemini ~3 days of free quota) belong to Week 5's judge comparison. Week 3's probes can use samples.
