# Week 6 results: dashboard, full benchmark run, README, demo

**Plan goal:** dashboard, full benchmark run, README, demo.
**Done when:** leaderboard and bias report on real data, 2-minute demo.

**Status: done, on real data, at $0. This closes the six-week plan.**
- **Dashboard:** `arbiter dashboard` serves a local FastAPI page with the leaderboard, bias report, judging modes, calibration, panel and cost, and every run, all read from the result store.
- **Full benchmark:** every headline experiment from Weeks 1–6 (26 of them, 12,991 judgments) re-ran from the cache with **0 model calls and $0**. Every one is **identical, verdict by verdict, to its original run**.
- **Larger hosted samples, on one day's free quota:** Gemini went from 180 to 600 test cases and Groq from 180 to 320. The panel comparison now rests on 320 shared cases.
- **Demo and README:** a 2-minute demo (terminal script and dashboard walkthrough), and a README rewritten as the project's front page.

Headlines added this week (MT-Bench expert votes, test split, 95% cluster-bootstrap CIs):
- **The panel result holds on 320 shared cases.**
  - The majority of three judges is **−1.0 point [−2.4, +0.2]** against the best single judge (Gemini) with ties included, and **+0.4 [−1.1, +2.0]** on expert-decided votes. It costs 1.2× Gemini's list price.
  - Against the other two judges it is now clearly better: **+2.6 [+0.3, +5.1]** over Groq and **+2.3 [+0.0, +5.0]** over Qwen.
- **Unanimity still sorts the cases.** All three judges agree on 74.7% of cases, and those verdicts match 80.4% [75.2, 84.7] of expert votes. Where they split: 46.8% [38.6, 54.6].
- **Gemini on 600 cases:** 85.4% [82.0, 88.5] without ties, against an expert-vs-expert ceiling of 82.0% on the same cases. On those 600 cases it beats Qwen by **+5.4 points [+2.5, +8.9]** with ties. The gap is +2.3 [−0.2, +5.1] on expert-decided votes, so most of it comes from Qwen rarely saying "tie".

Date: 2026-10-30.

---

## 1. Deliverables

| Deliverable | What was built | Where | Evidence | State |
|---|---|---|---|---|
| Dashboard | One page: headline tiles (each read from a report, none typed in), tabs for Leaderboard, Bias, Judging modes, Calibration, Panel & cost, Runs (filterable) and About; SVG charts inline with tooltips; light and dark mode; works without JavaScript | `arbiter/dashboard/` (`snapshot.py`, `md.py`, `page.py`) | `docs/img/dashboard.png`, `reports/dashboard.html` | Done |
| Dashboard server | FastAPI + Uvicorn, read-only, bound to 127.0.0.1 by default. Routes `/`, `/api/summary`, `/api/runs`, `/api/runs/{id}`, `/figures/{name}.svg`, `/api/refresh`, `/healthz`. Snapshot built at startup | `arbiter/dashboard/app.py`, `arbiter dashboard` | Endpoint checks (section 4); `tests/test_dashboard.py` | Done |
| Static export | The same page as one self-contained file | `arbiter dashboard --export reports/dashboard.html` | 79 KB, opens without a server | Done |
| Full benchmark run | Every headline experiment re-run with `--cache-only` (a call missing from the cache is an error, never a request) and compared with its original run | `arbiter/benchmark.py`, `arbiter benchmark`, `--cache-only` on `arbiter run` | `reports/full_benchmark.md` | Done |
| Leaderboard and bias report on real data | Both on the full 1,251-case test split (Qwen and the baselines) and on hosted samples (Gemini 600, Groq 320, all three on 50) | `reports/leaderboard_test.md`, `reports/bias_table_test.md`, dashboard tabs | Section 3 | Done |
| 2-minute demo | Terminal walkthrough (`--pause` for live use; about 10 s straight through, all from the cache) and a walkthrough of the dashboard tabs | `scripts/demo.sh`, `docs/DEMO.md` | Ran end to end | Done |
| README | Rewritten as the front page: what it is, headline findings, screenshot, quickstart, how it stays free | `README.md` | | Done |
| Docker | `Dockerfile` and `docker-compose.yml` for the dashboard, published on 127.0.0.1 only, no keys in the image, data and results mounted | repo root | **Not built or run yet** | Written, untested |
| Paired mode differences in `arbiter modes` | Carried over from Week 4 | `score_report.paired_mode_differences` | Matches the Week 4 script exactly | Done |

---

## 2. Tasks performed

1. Extended the hosted judges on one day's free quota: Gemini `--limit 600` (420 new cases, 437 calls including repair turns, of 500/day) and Groq `--limit 320` (140 new calls, about 170K of 200K daily tokens). The earlier cases came from the cache.
2. Installed FastAPI 0.162 and Uvicorn 0.54 into `.venv` (about 1 MB from PyPI). They are listed as the `web` extra in `pyproject.toml`.
3. Built the snapshot, the Markdown-to-HTML converter, the page and the FastAPI app, plus `arbiter dashboard`.
4. Added `--cache-only` (`CacheOnlyMiss`) and the full benchmark with its manifest and original-run matching.
5. Moved the Week 4 paired mode differences into `arbiter modes`.
6. Wrote the demo script, the walkthrough and the Docker files.
7. Ran the full benchmark, rebuilt every report and the static dashboard, and took the screenshot.
8. Added 12 tests (`test_dashboard.py` 9, `test_benchmark.py` 3), then rewrote the README and finished the docs.

---

## 3. Results

### 3.1 Full benchmark: reproduction from the cache

From `reports/full_benchmark.md`:

| | |
|---|---|
| Experiments re-run | **26 of 26** (Weeks 1–6) |
| Judgments | 12,991 |
| Model calls | **0** (cache-only: a miss would have been an error) |
| Spent | **$0.00** |
| Identical to the original run | **26 of 26**, verdict by verdict (scores too for the score modes) |
| Wall time | 16 s, including rebuilding every report and the dashboard |

The original run is the oldest complete run with the same fingerprint, so each check is against the run that made the real calls. The three plain baselines date from before the Week 2 fingerprint change; they are matched on the same judge, data and exact case set instead, and marked as such. Qwen's 1 pairwise and 24 rubric parse failures reproduce as failures too: they are part of the recorded result.

### 3.2 Leaderboard on real data

**Full test split, 1,251 cases** (no ties / with ties):

| Judge | Accuracy, no ties | κ, no ties | Accuracy, with ties |
|---|---|---|---|
| Experts vs experts (ceiling) | 81.9% [78.2, 86.2] | 0.638 | 65.2% [60.7, 69.7] |
| **Qwen 3.5 9B (local)** | **80.2% [77.5, 83.3]** | 0.604 | 63.1% [59.1, 66.9] |
| Prefer the longer answer | 70.8% [67.4, 74.2] | 0.417 | 55.2% [51.1, 58.7] |
| Always A | 50.2% | 0.000 | 38.8% |
| Random | 48.0% | −0.040 | 33.0% |

**Hosted judges, larger samples this week:**

| Judge | Cases | Accuracy, no ties | Accuracy, with ties | Ceiling on these cases (no ties / with ties) |
|---|---:|---|---|---|
| Gemini 3.5 Flash-Lite | 600 | **85.4% [82.0, 88.5]** | 71.7% [67.9, 75.7] | 82.0% / 67.1% |
| gpt-oss-120b (Groq) | 320 | 84.6% [79.7, 89.3] | 69.4% [64.0, 74.5] | 83.4% / 69.9% |

Each sample is compared only with itself; the leaderboard keeps them in separate tables. On Gemini's 600 cases, Qwen scores 66.3% with ties and 81.5% expert-decided, against Gemini's 71.7% and 83.8%. The paired difference is +5.4 [+2.5, +8.9] with ties and +2.3 [−0.2, +5.1] expert-decided.

The bias report is unchanged from Week 3 (Qwen full split: flip rate 23.4% [19.8, 27.0], first-position preference +14.8%, verbosity −11.3%). It is on the dashboard's Bias tab and in `reports/bias_table_test.md`.

### 3.3 Panel vs best single judge, 320 shared cases

| Judge or panel | With ties | Expert-decided | Judge ties | List price / 1k | p50 latency |
|---|---|---|---:|---:|---:|
| **Gemini** | **73.0% [67.9, 77.4]** | 86.0% [81.8, 89.6] | 6.9% | $1.33 | 2.9 s |
| Qwen | 69.7% [64.3, 74.7] | 84.6% [79.9, 88.7] | 3.8% | $0 | 9.1 s |
| Groq | 69.4% [63.8, 74.5] | 83.8% [79.1, 88.5] | 3.1% | $0.26 | 0.8 s |
| Panel of three (majority) | 72.0% [66.8, 76.6] | 86.4% [82.3, 89.9] | 5.0% | $1.59 | 13.7 s |
| Panel of three (confidence-weighted) | 71.7% [66.2, 76.3] | 86.4% [82.3, 89.9] | 4.7% | $1.59 | 13.7 s |
| Gemini + Qwen | 71.2% | 79.3% | 19.1% | $1.33 | |
| Gemini + Groq | 70.2% | 78.9% | 17.5% | $1.59 | |
| Groq + Qwen | 67.8% | 75.5% | 21.6% | $0.26 | |

| Paired difference (with ties / expert-decided) | 180 cases (Week 5) | **320 cases (Week 6)** |
|---|---|---|
| Panel of three − Gemini | −1.2 [−3.1, +0.6] / +0.0 | **−1.0 [−2.4, +0.2] / +0.4 [−1.1, +2.0]** |
| Panel of three − Qwen | +0.9 [−1.9, +4.2] / +0.0 | **+2.3 [+0.0, +5.0] / +1.8 [−0.6, +4.9]** |
| Panel of three − Groq | +2.9 [−0.3, +6.5] / +2.1 | **+2.6 [+0.3, +5.1] / +2.6 [+0.0, +5.5]** |
| Two-judge panels − Gemini | −1.5 to −5.3 | −1.8 to −5.2 (expert-decided −6.7 to −10.5) |

| Keep only these cases | Kept | With ties | Expert-decided |
|---|---:|---|---|
| All three agree | 239 of 320 (74.7%) | **80.4% [75.2, 84.7]** | 93.1% |
| They split | 81 | 46.8% [38.6, 54.6] | |
| Gemini's 239 most confident | 239 | 79.5% [74.1, 84.3] | 89.9% |
| Groq's / Qwen's 239 most confident | 239 | 76.8% / 74.4% | 87.2% / 88.2% |

- **The Week 5 conclusion stands, with tighter intervals.** A panel doesn't beat the best single judge, but it is now measurably better than the two weaker ones. Choosing in advance which judge is best is exactly what you can't do, so the panel protects against picking a weaker judge, for 3× the calls.
- **Unanimity is still the panel's main use.** As a filter for human review it beats every single judge's own confidence at the same coverage (80.4% vs 79.5% / 76.8% / 74.4%), though the margin over Gemini is small.
- Gemini's latency today (p50 1.6 s on its 420 new calls) was back to its 10-27 level, after the slow 10-29 run.

### 3.4 Cost of the whole project

| Judge | Runs | Fresh calls | Input tokens | Output tokens | Recorded spend | List-price equivalent |
|---|---:|---:|---:|---:|---:|---:|
| Gemini 3.5 Flash-Lite | 16 | 903 | 919,828 | 332,628 | **$0.00** | $1.11 |
| gpt-oss-120b (Groq) | 18 | 623 | 598,790 | 97,094 | **$0.00** | $0.15 |
| Qwen 3.5 9B (local) | 22 | 5,478 | 5,824,745 | 699,636 | **$0.00** | $0 |

At list price, every hosted judgment made across the six weeks would have cost **$1.26**. Recorded spend is **$0.00**. Run counts include this week's reproduction runs, which made no calls.

---

## 4. Checks

| Check | Result |
|---|---|
| Tests | **234 passing** in about 4 s (239 at the end of Week 6; 5 were removed later with an unused paid adapter. Week 6 added `tests/test_dashboard.py`, 9 tests: Markdown tables, headings, lists, escaping and unsafe links; the page renders and escapes; FastAPI routes, warm start, NaN → null, refresh, figures refusing anything but existing SVGs; the snapshot end to end on a temporary store. And `tests/test_benchmark.py`, 3 tests: a cache-only re-run makes zero calls and is identical; the original run is the one compared; cache-only refuses uncached calls without sending anything) |
| Dashboard endpoints (live) | `/healthz` ok; `/` 200; `/api/summary` tiles match the reports; `/api/runs/{id}` 200, unknown 404; `/figures/frontier_test.svg` 200; `..%2f..%2f.env` 404; listening on 127.0.0.1 only |
| Dashboard by eye | Overview, Panel & cost and Runs rendered and checked in dark mode; a wrapping date column fixed |
| Hosted runs | Gemini 600/600 ok, Groq 320/320 ok, no quota stop |
| Free-only lock | No config sets `allow_paid = true`; recorded spend $0.00 everywhere; the dashboard and benchmark make no model calls |
| Memory | Under 1 GB throughout. Ollama ran only during the benchmark, at 37 MB, with no model loaded |

---

## 5. Problems found and fixed

| Problem | Fix |
|---|---|
| The first page load took 10 s while the snapshot built | The snapshot is built when the server starts (`warm=True`) |
| Tiles used 1,000 bootstrap resamples, so their CIs differed in the last digit from the docs | Tiles use 2,000, like the per-run reports |
| Reproduction checks matched the previous copy instead of the original | The comparison now takes the oldest run with the same fingerprint, so a broken run can't be checked against itself |
| The three Week 1 baseline runs had an older fingerprint, so no original was found | Fall back to the same judge, dataset, probe and exact case set, marked ¹ in the report |
| A re-run "from the cache" could still call a model on a miss | `--cache-only`: a miss raises `CacheOnlyMiss` and nothing is sent |

---

## 6. Artifacts

| Kind | Path or ID |
|---|---|
| Dashboard | `arbiter dashboard` (live), `reports/dashboard.html` (static), `docs/img/dashboard.png` |
| Full benchmark | `reports/full_benchmark.md` / `.json` |
| Leaderboard, bias, modes, calibration, panel | `reports/leaderboard_test.md`, `bias_table_test.md`, `modes_test.md`, `calibration_table_test.md`, `panel_test.md` / `.json`, `frontier_test.svg`, `reliability_test_1251cases.svg` |
| Gemini 600-case run | `gemini35flashlite-pairwise-v1-20261030-194034-caabd8-2381` |
| Groq 320-case run | `groq-gptoss120b-pairwise-v1-20261030-194034-204bfe-1b25` |
| Demo | `scripts/demo.sh`, `docs/DEMO.md` |
| Docker | `Dockerfile`, `docker-compose.yml`, `.dockerignore` |
| Code | `arbiter/dashboard/`, `arbiter/benchmark.py`, `arbiter/cache.py` (`cache_only`), `arbiter/config.py` (`apply_overrides`), `arbiter/score_report.py` (`paired_mode_differences`) |

## 7. Reproduce

```bash
.venv/bin/pip install -e ".[dev,web]"
# Larger hosted samples (free; earlier cases come from the cache)
.venv/bin/arbiter run configs/gemini_flash_lite.toml --limit 600
.venv/bin/arbiter run configs/groq_gptoss120b.toml --limit 320
# Reproduce everything from the cache, then rebuild the reports and the static dashboard ($0, seconds)
./scripts/start_ollama.sh && .venv/bin/arbiter benchmark && ./scripts/stop_ollama.sh
# Dashboard and demo
.venv/bin/arbiter dashboard                     # http://127.0.0.1:8000
./scripts/demo.sh --pause
docker compose up                               # needs Docker; not tested yet
```

## 8. Open items after the plan

The six-week plan is complete. Worth doing next, all free:
- **Full test split for the hosted judges:** about 6 more days of Groq quota (931 cases) and 2 of Gemini (651).
- **A second local judge from another model family**, so a panel has more independent errors. llama3.1:8b (a 4.9 GB download) is one option.
- **Dev-split runs for the hosted judges,** to choose the "best single judge" and fit recalibration without touching test.
- **A v2 score template** that accepts a reply missing only its final brace (Qwen's 24 rubric failures).
- **Build and run the Docker image.**
- **Stretch goals from the plan:** debiasing with the measured position effect, a CI regression gate, active labeling.
