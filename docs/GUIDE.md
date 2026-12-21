# Arbiter build guide

How Arbiter is put together, bottom to top: what each piece is, why it exists, what it is built with, and the details that are easy to get wrong. The project was built in six one-week stages; "W1" to "W6" say which stage a piece comes from.

**Contents**

1. [The problem in one page](#1-the-problem-in-one-page)
2. [Concepts you need](#2-concepts-you-need)
3. [Map: what is what](#3-map-what-is-what)
4. [The build, bottom to top](#4-the-build-bottom-to-top)
5. [One case, start to finish](#5-one-case-start-to-finish)
6. [Tech stack and why](#6-tech-stack-and-why)
7. [Results and how to read them](#7-results-and-how-to-read-them)
8. [What each week delivered](#8-what-each-week-delivered)
9. [Running the free judges](#9-running-the-free-judges)
10. [Details that are easy to get wrong](#10-details-that-are-easy-to-get-wrong)

---

## 1. The problem in one page

AI teams can't hand-label every model output, so they ask another model to grade it. That's "LLM-as-judge". The trouble is that judges have systematic biases: they favour the answer shown first, longer answers, and answers from their own model family. A naive setup reports confident numbers that quietly disagree with people.

Arbiter treats **the judge itself as the thing under test**. The headline number is **judge-human agreement**: how often the judge picks the same winner as human experts. Everything else (bias probes, calibration, panels) explains where and why that number falls short.

```
Evaluation dataset (prompts, two responses, human votes)
        |
Eval orchestrator  (batching, concurrency, resume)      <- bias-probe engine (Week 3)
        |
Judge-call cache   (content-hash keyed)
        |
Judge adapters     (Groq, Gemini, Ollama)
        |
Result store       (verdicts, tokens, cost)
        |
Metrics engine     (agreement, bias, score modes, calibration)  <- human labels
        |
Reports / leaderboard / dashboard (FastAPI, read-only)
```

Weeks 1 to 6 built every box (the bias-probe engine came in Week 3; score modes and calibration in Week 4; the judge panel and cost accounting in Week 5; the dashboard and the full benchmark in Week 6). The adapters are Groq and Gemini (free tiers) and Ollama (local).

---

## 2. Concepts you need

**Pairwise judging.** The judge sees one prompt and two responses (A and B) and says which is better, or "tie". Used for model-vs-model comparison. (Pointwise scoring and reference-based grading come in Week 4.)

**Presentation space.** "A" always means "the response shown first". Human votes are converted into the same space, so judge labels and human labels can be compared directly.

**Agreement (accuracy).** The share of (judge verdict, human vote) pairs where the two match.

**Two setups, from the MT-Bench paper (Zheng et al., 2023):**
- *with ties*: three classes (A, B, tie); every pair counts.
- *no ties*: drop any pair where either side said "tie". What's left asks "did they pick the same winner?" This is the number most papers lead with.

**Cohen's kappa.** Agreement corrected for chance:

```
kappa = (p_observed - p_chance) / (1 - p_chance)
```

`p_chance` is the agreement you'd get if both raters labelled at random with their own label frequencies. Why it matters: a judge that always says "A" gets about 50% no-tie accuracy on a balanced set, which sounds fine. Its kappa is exactly 0, which tells the truth. Rough scale: 0 = chance, 0.4 = moderate, 0.6 = substantial, 1 = perfect.

**The human ceiling.** Experts disagree with each other too. On MT-Bench, two experts pick the same winner about 82% of the time (no ties). A judge can't be expected to agree with one expert more than experts agree among themselves, so this is the realistic ceiling.

**Bootstrap confidence interval.** Resample the data with replacement 2,000 times, recompute the metric each time, and take the middle 95% of the results. That range tells you whether a gap between two judges is real or noise.

**Cluster (grouped) bootstrap.** The pairs aren't independent: every case from one MT-Bench question shares that question's difficulty. If you resample single pairs, you pretend to have ~2,000 independent observations and the intervals come out too narrow. Arbiter resamples **whole questions** instead. Same instinct as grouped cross-validation in clinical ML: resample the unit that is actually independent. The test suite has a case that shows grouped intervals are more than twice as wide as naive ones on clustered data.

**Content-hash caching.** Hash everything that can change a model's answer into a key; store the answer under that key. Same inputs give the same key, so the stored answer comes back without an API call. That makes re-runs free and exactly reproducible.

**Prompt drift.** Someone tweaks the prompt "slightly" and every comparison with older runs is silently invalid. Arbiter prevents this with versioned templates and a lock file of their content hashes.

**Data leakage.** If you tune the prompt by looking at the cases you report on, the reported number is optimistic. Arbiter splits the data into **dev** (tuning) and **test** (reporting) by question.

---

## 3. Map: what is what

| File | What it is | Built in |
|---|---|---|
| `pyproject.toml` | Package definition, dependencies, the `arbiter` command | W1 |
| `arbiter/types.py` | Core data types: `PairwiseCase`, `HumanVote`, `ModelResponse`, `Verdict`; `ScoreCase` and `Verdict.scores` for the score modes | W1, W4 |
| `arbiter/hashing.py` | Deterministic hashing: canonical JSON, SHA-256, `stable_unit` | W1 |
| `arbiter/data/mtbench.py` | MT-Bench loader: download, checksum, group votes, fix order, split; nested sampling by case or by question | W1, W4 |
| `arbiter/data/scoresets.py` | Score-mode datasets: every MT-Bench answer, the math/reasoning/coding answers with gold answers, HelpSteer2 with human 0-4 ratings | W4 |
| `arbiter/data/datasets.py` | Dataset registry: name → judging mode, loader, fingerprint | W4 |
| `arbiter/templates/pairwise_v1.toml` | The pairwise judge prompt, version 1 | W1 |
| `arbiter/templates/{pointwise,single,reference}_v1.toml` | Score-mode prompts: 5-criterion 0-4 rubric; one 1-10 score; the same 1-10 score against a gold answer | W4 |
| `arbiter/templates/__init__.py` | Template registry, rendering, content hash, lock check | W1 |
| `arbiter/templates/templates.lock.json` | Locked hash of every released template | W1 |
| `arbiter/parsing.py` | Strict parsers for the judge's JSON reply (pairwise verdict; per-criterion scores) | W1, W4 |
| `arbiter/judges/base.py` | The two interfaces: `ModelClient` and `Judge` | W1 |
| `arbiter/judges/groq_client.py` | Groq adapter, free plan only (official `groq` SDK), gpt-oss-120b, paid-plan tripwire | W2+ |
| `arbiter/judges/gemini_client.py` | Gemini adapter, free tier only (official `google-genai` SDK) | W2+ |
| `arbiter/judges/ollama_client.py` | Ollama adapter for local open-weight models (stdlib HTTP) | W2+ |
| `arbiter/judges/ratelimit.py` | Requests-per-minute limiter for free tiers | W2+ |
| `arbiter/judges/keys.py` | Key-format check (prefix only, never prints the key): catches missing, quoted or swapped keys | W1 |
| `arbiter/judges/llm_judge.py` | LLM judges: template + client + parser + repair retries (`PairwiseLLMJudge`, `ScoreLLMJudge`) | W1, W4 |
| `arbiter/judges/baselines.py` | Random, always-A, prefer-longer judges | W1 |
| `arbiter/judges/fake.py` | Scripted fake model for tests and dry runs | W1 |
| `arbiter/judges/__init__.py` | `build_judge(config)` factory and the free-only lock (`check_billing`) | W1, W2+ |
| `arbiter/config.py` | Run config (TOML) and the run fingerprint | W1 |
| `arbiter/pricing.py` | Per-model token prices, cost per call; list-price equivalents for the free judges (never charged, never used by the free-only lock) | W1, W5 |
| `arbiter/store.py` | SQLite result store (runs, verdicts) | W1 |
| `arbiter/orchestrator.py` | Concurrent, resumable batch runner; run comparison | W1 |
| `arbiter/cache.py` | Content-hash judge-call cache | W2 |
| `arbiter/metrics/agreement.py` | Label pairs, accuracy, Cohen's kappa, confusion matrix | W2 |
| `arbiter/metrics/bootstrap.py` | Cluster bootstrap confidence intervals | W2 |
| `arbiter/report.py` | Per-run report, Markdown rendering, leaderboard | W2 |
| `arbiter/probes.py` | Bias-probe transforms: swap the answers (position), pad one answer with a restatement (verbosity) | W3 |
| `arbiter/metrics/bias.py` | Flip rate, first-position preference, verbosity effect, self-preference gap, agreement split by order-consistency | W3 |
| `arbiter/bias_report.py` | Pairs a base run with its probe runs; bias report and bias table | W3 |
| `arbiter/metrics/scores.py` | Score-mode metrics: Spearman, Kendall, Pearson, QWK, exact/within-1, within-prompt pairs, scores → pairwise verdicts | W4 |
| `arbiter/score_report.py` | Score-mode report per run; `modes_table` (pairwise vs single vs reference on the same pairs) | W4 |
| `arbiter/metrics/calibration.py` | ECE, MCE, Brier, overconfidence, AUROC, reliability bins, order-consistency as a confidence signal | W4 |
| `arbiter/calibration_report.py` | Calibration report per run, table across judges | W4 |
| `arbiter/plots.py` | Reliability diagram and cost-quality frontier as standalone SVGs (light and dark, hover tooltips) | W4, W5 |
| `arbiter/metrics/panel.py` | Panel voting rules (majority, confidence-weighted, both answer orders), paired comparisons on identical votes, unanimity | W5 |
| `arbiter/costs.py` | Cost and latency accounting: tokens and list-price equivalent per judgment, recorded spend, p50/p95 latency, throughput | W5 |
| `arbiter/panel_report.py` | Panel vs best single judge (verdict and score panels), cost accounting, frontier chart; `arbiter panel` | W5 |
| `arbiter/dashboard/` | The dashboard: `snapshot.py` (every report and headline number from the store), `md.py` (report Markdown → HTML, escaped), `page.py` (one self-contained page), `app.py` (FastAPI, read-only) | W6 |
| `arbiter/benchmark.py` | Full benchmark: every headline experiment re-run with `--cache-only` and checked against its original run; `arbiter benchmark` | W6 |
| `scripts/demo.sh`, `docs/DEMO.md` | The 2-minute demo: a terminal script and a dashboard walkthrough | W6 |
| `Dockerfile`, `docker-compose.yml` | The dashboard in a container, published on 127.0.0.1 only (not tested yet) | W6 |
| `arbiter/cli.py` | Command-line interface | W1-2 |
| `configs/*.toml` | Committed run configs: Gemini Flash and Flash-Lite, two Ollama models, baselines, dry run | W1-2+ |
| `.env.example` | Template for `.env`, which holds `GROQ_API_KEY` and `GEMINI_API_KEY` | W2+ |
| `tests/` | 234 tests | W1-6 |
| `data/raw/`, `data/processed/` | Downloaded parquet; built cases (git-ignored, rebuildable) | W1 |
| `store/results.sqlite` | All runs and verdicts (`store/` is created locally, not in the repository) | W1 |
| `store/cache.sqlite` | All judge calls ever made | W2 |
| `reports/` | Generated reports and leaderboard | W2 |

---

## 4. The build, bottom to top

Each layer only depends on the layers below it. That order is also the order to read the code in.

### Layer 0: environment

- **Python 3.13** in a virtualenv at `.venv/`. Installed in editable mode (`pip install -e ".[dev]"`), so code edits take effect without reinstalling, and the `arbiter` command exists in `.venv/bin/`.
- **Dependencies:** `groq` (official Groq SDK, 1.7), `google-genai` (official Gemini SDK, 2.33), `numpy`, `scipy`, `scikit-learn` (used only in tests, to cross-check kappa), `pandas` + `pyarrow` (to read the parquet file), `python-dotenv` (loads `.env`), `pytest`.
- **Standard library does the rest:** `sqlite3` (store and cache), `tomllib` (configs and templates), `hashlib`, `concurrent.futures` (thread pool), `argparse` (CLI), `string.Template` (prompt rendering). There is no ORM and no task queue. FastAPI and Uvicorn (the optional `web` extra) serve only the dashboard.

### Layer 1: types and hashing

`types.py` holds plain dataclasses, not pydantic: they serialize to JSON and SQLite easily and need no extra dependency.

- `PairwiseCase`: one prompt with two candidate conversations and all the human votes on it. `answer("A")` returns the assistant message being judged (the first or second assistant turn, depending on `turn`).
- `ModelResponse`: what one model call returns: text, tokens, cost, latency, stop reason, and whether it came from the cache.
- `Verdict`: the judge's decision on one case plus everything needed to audit it: status, attempts, tokens, original cost, marginal cost, cache keys, the raw reply. It has a `variant` field (`"base"`, `"swapped"` or `"padded"`), so the bias probes need no separate tables.

`hashing.py` is small but load-bearing:
- `canonical_json` sorts keys and strips whitespace, so the same data always gives the same string. Without it, `{"a":1,"b":2}` and `{"b":2,"a":1}` would hash differently and the cache would miss.
- `stable_unit(key)` maps a string to a number in [0, 1). It's used for every "random but fixed" choice: the dev/test split, presentation order, sampling, and the random baseline. **Python's built-in `hash()` can't be used for this**: it is salted per process, so it changes on every run.

### Layer 2: data (MT-Bench human judgments)

Source: `lmsys/mt_bench_human_judgments` on Hugging Face, the `human` split. **3,355 rows; each row is one expert's vote** on one comparison: question id, two model names, both models' two-turn conversations, which turn was judged, and the winner (`model_a`, `model_b`, or `tie`). Six models, from GPT-4 down to LLaMA-13B, over 80 questions in 8 categories.

What `build_cases` does to the rows, and why:

1. **Groups votes into cases.** A case is (question, turn, unordered model pair). 3,355 votes become 1,814 cases; 961 cases have two or more votes. Every vote is kept, not collapsed to a majority (see Layer 10).
2. **Fixes the presentation order.** The raw rows list the two models in inconsistent order (1,787 rows aren't alphabetical). If we had shown models alphabetically, `alpaca-13b` (weak) would always be shown before `gpt-4` (strong). Then "the judge prefers B" would partly mean "the judge prefers GPT-4", and position bias would be mixed up with model quality. Instead, a hash of the case id flips a fixed coin per case. Result: A and B human labels are balanced (1,263 vs 1,312), and the always-A baseline lands at ~50% no-tie accuracy, as it should.
3. **Converts votes to presentation space.** Each vote's winner (`model_a` of *that row*) is turned into a model name, then into "A" or "B" according to the case's presentation order. A test checks that two experts who saw the pair in opposite orders but picked the same model get the same label.
4. **Assigns a dev/test split by question, stratified by category.** 3 of the 10 questions in each category go to dev (24 questions, 563 cases); the other 56 questions (1,251 cases) are test. Splitting by **question**, not by case, keeps both turns and all model pairs of a prompt on the same side, so nothing about a test prompt can leak into prompt tuning.
5. **Checks consistency.** If one model has two different conversations for the same question, it raises an error rather than picking one.

`fetch()` downloads the file, compares its SHA-256 with the pinned checksum (it warns if Hugging Face re-exports a different file), writes the cases to `data/processed/mtbench_human.jsonl`, and writes a manifest. The hash of the processed file (the **dataset fingerprint**) goes into every run's fingerprint.

`select_cases(cases, limit)` gives a fixed pseudo-random subset. Taking the first N cases by id would only ever pick writing questions (ids 81-90), so it orders by hash instead. A bigger limit is always a superset of a smaller one, so `--limit 50` then `--limit 200` reuses the first 50 from cache.

### Layer 3: prompt templates

`templates/pairwise_v1.toml` holds the system prompt, the user prompt for turn 1 (question + two answers), the user prompt for turn 2 (both full conversations; judge the second answer), and a **repair** prompt for malformed replies.

Design choices in the prompt:
- Explicit rules against position, length, and name bias. (Week 3 measures whether the judge actually follows them.)
- "Correctness matters most" for math, reasoning, and coding, where MT-Bench judges are known to be fooled by confident wrong answers.
- Output is a JSON object with `rationale` **first**, then `verdict`, then `confidence`. Putting the rationale first means the model writes its reasoning before it commits to a verdict.
- `confidence` is defined as "your probability that your verdict matches a careful expert". That definition is what makes it calibratable in Week 4.
- Placeholders use `string.Template` (`$question`) instead of `str.format` (`{question}`). The prompt contains literal JSON braces, and MT-Bench answers contain `$` and `{}` (code, prices). `string.Template` only parses the template itself, never the inserted text. There's a test with tricky content to prove it.

**Versioning.** A template's identity is `pairwise@v1`, and its fingerprint is a SHA-256 of every field that affects what the model sees (comments and description excluded). `templates.lock.json` records the hash of every released version. `templates.load()` refuses to run a template whose hash doesn't match its locked entry, and `templates lock` refuses to overwrite an existing entry. So the only way to change a prompt is to add `pairwise_v2.toml`, which makes every prompt change a tracked experiment.

### Layer 4: the strict parser

`parse_pairwise(text)` accepts exactly one JSON object (optionally inside a ```json fence) with a non-empty `rationale`, a `verdict` of A, B, or tie (any case), and a numeric `confidence` between 0 and 1. Anything else raises `ParseError` with a specific reason: prose before the JSON, a missing field, verdict "C", confidence 1.5, confidence `true` (Python treats `bool` as an `int`, so this is checked explicitly).

**It never guesses.** It doesn't search prose for "Assistant A is better". A parse failure is reported as a parse failure and excluded from agreement. Scoring a guess would quietly inflate or deflate the headline number.

Why JSON in plain text and not the API's structured outputs feature: the same template has to work across providers (Groq, Gemini, Ollama) so judges can be compared fairly. Structured outputs could be a provider-specific option later; the parser stays the safety net either way.

### Layer 5: the adapter interface

`judges/base.py` defines two small interfaces (Python `Protocol`s):

- **`ModelClient`**: `complete(system, messages) -> ModelResponse`, plus `identity()` (every setting that can change the output). One adapter per provider.
- **`Judge`**: `judge(case) -> Verdict`, plus `describe()` (settings that define the judge).

Splitting these is what lets the cache sit *between* the judge and the provider, and lets baseline judges skip models entirely.

### Layer 5b: the free judges, and how Arbiter guarantees $0

The project runs on free judges only: Groq's free plan, Gemini's free tier, and local Ollama. Several layers make that hold.

**1. The free-only lock** (`judges/__init__.py: check_billing`). Every adapter declares `billing = "free"` or `"paid"`; an adapter that doesn't declare it counts as paid. `build_judge` refuses a paid adapter unless the run config sets `allow_paid = true` under `[runtime]`, and every shipped config has `allow_paid = false`. The refusal happens before a run record is created and before anything is sent. A test checks that a paid client is never called, and another that every shipped config keeps the lock on.

**2. The Gemini adapter** (`gemini_client.py`, official `google-genai` SDK, `client.models.generate_content`):
- **Key:** read from `GEMINI_API_KEY` only and passed in explicitly. Left alone, the SDK prefers `GOOGLE_API_KEY` when both exist (it says so in its source), and that variable could hold a key from a billed Google Cloud project. Arbiter never reads it.
- **Endpoint:** pinned to the Gemini Developer API (AI Studio) with `enterprise=False, vertexai=False`. Vertex AI is always billed, and the SDK switches to it if `GOOGLE_GENAI_USE_VERTEXAI` is set in the environment. The explicit arguments override the environment.
- **Models:** only those on Google's free-tier list (`FREE_TIER_MODELS`, taken from the pricing page on 2026-10-26). `gemini-3.1-pro-preview`, for example, has no free tier and is rejected.
- **Why the free tier can't charge you:** Google only bills a project after a billing account is linked and prepaid (minimum $5). On a free-tier project, going over a limit returns HTTP 429. So the one rule is: never click "Set up billing" for the key's project.
- **Rate limits:** free Flash-Lite allows 15 requests per minute, Flash only 5. A `RateLimiter` spaces requests evenly, just under the limit (12/minute for Flash-Lite, one every 5 s; 4/minute for Flash), shared across worker threads. On a per-minute 429 the adapter waits for the `retryDelay` Google sends, then retries. On a **per-day** 429 (the quota id contains `PerDay`, or `limit: 0`, meaning the model has no free quota for this project) it raises `QuotaExhaustedError`. The orchestrator then stops the run cleanly, leaves unjudged cases open, and `--resume` continues after the quota resets at midnight Pacific. The SDK's own retries are turned off (`attempts=1`) so the adapter is the only place retry logic lives.
- **Thinking:** Gemini 3.x Flash models think by default. `thinking_level` (`minimal`/`low`/`medium`/`high`, depending on the model) is set in the config and is part of the cache key. Thought parts are excluded from the reply text, and thought tokens are counted in `output_tokens`.
- **Blocked output:** finish reasons like `SAFETY` or `PROHIBITED_CONTENT`, or a blocked prompt, become status `refused`.
- **Provenance:** Google returns a `model_version` (for example `gemini-3.8-flash-001`); it's stored with each cached answer.
- **Data caveat:** Google may use free-tier prompts to improve its products. MT-Bench is public, so that's fine here; don't send private data through the free tier.

**3. The Groq adapter** (`groq_client.py`, official `groq` SDK, `chat.completions.with_raw_response.create`):
- **Why this judge:** `openai/gpt-oss-120b` is a strong open-weight reasoning model with fixed public weights, so anyone can reproduce the judge. It comes from OpenAI, and MT-Bench contains GPT-4 and GPT-3.5, so Week 3 can measure self-preference with it. It's also the replacement Groq recommends for most of the models it retired in 2026 (ten retirements that year, with 17-60 days' notice), so it's the model most likely to stay available.
- **Key and address:** read from `GROQ_API_KEY` only. The address is pinned to `https://api.groq.com`, because the SDK would otherwise follow a `GROQ_BASE_URL` environment variable. No `service_tier` is sent (flex and performance tiers are paid features).
- **Models:** an allowlist with each model's free-plan limits (`FREE_PLAN_LIMITS`): gpt-oss-120b and gpt-oss-20b, both 1,000 requests/day, 8,000 tokens/minute, 200,000 tokens/day. Retired models (Llama 3.3 70B, Kimi K2) and preview models are rejected. Note that Groq's own models page still listed the retired Llama models in Oct 2026, so the deprecations page is the one to trust.
- **Why the free plan can't charge you:** it has no payment method. Charges need an upgrade to the Developer plan plus a card. The rule: never upgrade the account.
- **Paid-plan tripwire:** a second safety net that works even if the rule is broken. Every Groq response, including 429s, carries `x-ratelimit-limit-requests` (requests/day) and `x-ratelimit-limit-tokens` (tokens/minute). On a free key those read 1,000 and 8,000. If either is more than 4 times the free value, the account has been upgraded: the adapter raises `PaidProviderBlocked` before the reply is used or cached, refuses every later call without sending it, and the orchestrator stops the run. The worst case on an upgraded account is that one request, a fraction of a cent. If Groq ever raises its free limits, the tripwire fails safe: it blocks and never spends.
- **The binding limit is tokens, not requests.** A judged case is about 1,500 tokens (1,100 prompt + reasoning + JSON), so the 200,000 tokens/day allow about 130 cases a day, and the 8,000 tokens/minute about 4 a minute. The limiter is set to 4 per minute (one every 15 s). A request bigger than 8,000 tokens would be rejected outright (HTTP 413), so the adapter refuses oversized prompts before sending: prompt (characters ÷ 3.5) + `max_tokens` (2,500) must fit. The longest MT-Bench prompt comes to about 7,000.
- **429s:** per-minute → wait the `retry-after` seconds Groq sends. Per-day (the message names "tokens per day (TPD)" or "requests per day (RPD)") → `QuotaExhaustedError` with Groq's "try again in ..." time; the run stops, and `--resume` continues later. Groq's daily window is rolling, not reset at midnight. SDK retries are off (`max_retries=0`) so the adapter sees every 429.
- **Determinism:** Groq accepts `temperature` and `seed`. Arbiter sends temperature 0 and seed 0, both in the cache key.
- **Reasoning:** gpt-oss reasons before answering; reasoning tokens count as completion tokens and against the daily budget. `reasoning_effort = "low"` by default to fit more cases per day (a medium-vs-low comparison is a good Week 5 experiment). `include_reasoning = false` keeps the reasoning out of the reply text.
- **Data:** Groq doesn't retain inference data by default.
- **Tests run the real SDK:** `tests/test_groq.py` swaps in `httpx.MockTransport`, a fake network layer, so the real `groq` SDK runs end to end against scripted responses (success, 429s with headers, 401, 413, 503, paid-plan headers) without leaving the machine.

**4. The Ollama adapter** (`ollama_client.py`, plain HTTP to Ollama's `/api/chat`, no extra dependency):
- **Local only:** the base URL must be `localhost`, `127.0.0.1` or `::1`. Ollama also offers *cloud* models (tags like `gpt-oss:120b-cloud`) that run on ollama.com and can require a paid plan; the adapter refuses them.
- **Silent truncation:** Ollama runs with a fixed context window (`num_ctx`). Its default was 4,096 tokens here, smaller than the longest MT-Bench prompt. A longer prompt is cut off silently, and the judge would grade half an answer. The configs set `num_ctx = 10240`. The longest MT-Bench prompt is 15,794 characters, which is at most ~5,300 tokens even at a pessimistic 3 characters per token. That leaves room for a repair turn and 2,048 output tokens. The adapter refuses any prompt that might not fit before sending it, and flags any reply whose `prompt_eval_count` reached `num_ctx`. A repair turn can be much longer than the original prompt, because it carries the judge's broken reply. In the full run, one reply rambled to the 2,048-token cap, and the repair prompt (about 25,000 characters) failed the strict check. Now, when a prompt is long, the output cap for that one call shrinks to the room that is left (`num_predict = min(max_tokens, num_ctx - estimate)`), and the adapter refuses only if fewer than 1,024 tokens would remain. This doesn't change the judge's identity or any normal-length call.
- **Weights identity:** a tag like `qwen3.5:9b` can point to new weights after a re-pull. The adapter looks up the model's **digest** (`/api/tags`), and the digest is part of the cache key and the run fingerprint. Re-pulled weights are a new experiment, never a stale cache hit. Looking up the digest also checks that Ollama is running and the model is downloaded, before a run starts.
- **Sampling:** `temperature 0` and a fixed `seed`. The cache makes re-runs exact either way.
- **Thinking:** Qwen 3.x models can think, which is much slower on a laptop. `think = false` by default and in the cache key; any `<think>...</think>` text is stripped from the reply.
- **Concurrency 1:** one model on one laptop processes one request at a time anyway.

**Which models and why (Gemini).** Google stopped publishing free-tier limits. A developer measured them on 2026-09-02 from the `quotaValue` field of 429 errors, with a fresh no-billing project: **3.x Flash models 5 requests/minute and 20/day; 3.5 and 3.1 Flash-Lite 15/minute and 500/day.** Google's developer forum has complaints about the same 20/day. At 20 a day, a full 1,251-case run on Flash would take two months, so **`gemini-3.5-flash-lite` is the main Gemini judge** (500/day, so the full test split in about 3 days via `--resume`), and `gemini-3.8-flash` is for small samples. The quota is per *project*: extra keys in one project don't add quota. Check your own numbers at [aistudio.google.com/rate-limit](https://aistudio.google.com/rate-limit). Locally, `qwen3.5:9b` (recent, fits 16 GB RAM) and `llama3.1:8b`. LLaMA-family models (llama-13b, vicuna, alpaca) are in MT-Bench, which makes the Llama judge useful for Week 3's self-preference probe. Gemini has no family member in MT-Bench, so self-preference can't be measured for it.

**`arbiter doctor`** checks all of this without any model calls: whether the key is present (values are never printed), whether `GOOGLE_API_KEY` or Vertex variables are set (noted, since Arbiter ignores them), each config's billing status, and whether Ollama is reachable and the model is downloaded.

**Fingerprint change.** With several providers, the run fingerprint is now built from the judge's own `describe()` output (its model identity, template hash, and retry setting) plus the dataset settings and hash. It no longer uses the raw config, so a setting that only matters to Ollama doesn't change a Gemini run's fingerprint.

### Layer 6: the content-hash cache (Week 2)

`cache.py`. The key is `SHA-256(canonical_json({cache schema version, provider identity (provider, model, max_tokens, effort), template ref + template hash, exact system prompt, exact messages}))`.

What's deliberately **not** in the key: the run id, timestamps, the case id, and the dataset name. Two runs that send identical prompts share one cached answer. That's what makes a re-run free.

The key includes the *rendered* prompt *and* the template hash. The rendered prompt alone would already catch most template changes; the hash is there to be explicit and to guard against two template versions that happen to render identically for some case.

`CachedClient` wraps any `ModelClient` and is itself a `ModelClient`. The judge doesn't know whether it's talking to the cache or the API.

What gets cached:
- **Successful replies: yes.**
- **Malformed replies and refusals: yes.** They're real model behaviour; replaying them keeps re-runs identical, including the repair turns.
- **API failures (network, 5xx, auth): never.** They're retried on the next run.

Storage is a separate SQLite file (`store/cache.sqlite`) from results, so you can wipe results without losing the stored answers. It's opened in WAL mode with one connection guarded by a lock, so the orchestrator's threads can share it; `INSERT OR IGNORE` means that if two threads race on one key, the first answer wins. Each row stores the full request JSON too, so any cached answer can be audited.

### Layer 7: judges

**`PairwiseLLMJudge.judge(case)`**:

1. Render the template for the case.
2. Call the (cached) client.
3. If the stop reason is `refusal`: status `refused`, stop.
4. Parse. On success: status `ok`, stop.
5. On `ParseError`: append the model's own bad reply as an assistant message and the repair prompt (with the specific reason) as a user message, then try again. Up to `max_parse_retries` (2) extra attempts. The conversation grows, so **each repair attempt gets its own cache key**, and a re-run replays the exact same repair sequence.
6. Still failing: status `parse_failed`, with the reason and the raw reply saved.

The verdict tracks `cost_usd` (what the calls cost when first made, even if replayed from cache) and `marginal_cost_usd` (what *this* run spent, 0 on cache hits) separately. Reports need both: "this judge costs $X per 1,000 judgments" and "this re-run cost $0".

**Baselines** (`baselines.py`) make no model calls:
- `random`: uniform over A, B, tie, seeded by case id, so reproducible.
- `always_a`: pure position bias.
- `longer`: picks the longer answer by characters. Pure verbosity bias.

They're the honest floor. An LLM judge's agreement means nothing without them, and here they turned up the biggest finding so far (Section 7).

**`FakeClient`** returns scripted replies and counts calls. Tests use it to prove things like "the second run made zero model calls".

### Layer 8: config and result store

`configs/*.toml` describe a run: dataset (name, split, limit), judge (kind, provider, model, template, max_tokens, reasoning effort, retries, or baseline strategy), runtime (concurrency, database paths). Unknown sections are rejected, so a typo like `[judges]` fails loudly instead of being ignored.

**Run fingerprint** = hash of (dataset settings, dataset fingerprint, the judge's `describe()`: model identity, template hash, retries). Runtime settings (paths, concurrency, the free-only flag) are excluded because they don't change results. Two runs with the same fingerprint are the same experiment.

`store.py` uses two SQLite tables:
- `runs`: config, fingerprint, judge description, dataset hash, split, **the exact list of case ids**, status, timing.
- `verdicts`: one row per (run, case, variant) with everything in `Verdict`. Primary key `(run_id, case_id, variant)`.

Storing the case list in the run means a resumed run judges exactly the same cases, even if the sampling code changes later. The SQL is plain on purpose, so moving to Postgres later is a connection-string change, not a redesign.

### Layer 9: orchestrator

`run_benchmark(config)`:

1. Load and select cases, build the cache and the judge, compute the fingerprint.
2. New run: id = `<name>-<UTC timestamp>-<fingerprint prefix>-<random 4 hex>`. The random suffix exists because two runs started in the same second collided during testing. Resume: load the run, **refuse if the fingerprint differs** (you can't resume a run with a different prompt or model), and judge only the cases without a finished verdict.
3. A thread pool (`concurrency`, default 8) runs `judge.judge(case)`. API calls spend most of their time waiting on the network, so threads are enough; no asyncio needed. **Only the main thread writes to the store**, and each verdict is committed as it arrives, so Ctrl-C or a crash loses nothing.
4. **Fail fast:** if the first 5 results are all errors (bad key, wrong model id, provider down), cancel the rest instead of burning through 1,251 failures.
5. A run is `complete` when every case has a final status (`ok`, `parse_failed`, or `refused`). Cases with `error` stay unfinished and are retried on `--resume`.

`compare_runs(a, b)` checks that two runs gave the same (status, verdict) on every shared case, and reports both runs' marginal cost and how much of run B came from cache. It's the Week 2 "done when" check as a command.

### Layer 10: metrics (Week 2)

`metrics/agreement.py`:
- `judge_human_pairs`: one `LabelPair` per (scored verdict, human vote). A case with three expert votes contributes three pairs. That matches the MT-Bench paper and uses every label. A majority vote would throw away expert disagreement and need an arbitrary tie-break. Verdicts that aren't `ok` are skipped and reported as coverage.
- `human_human_pairs`: every pair of distinct experts on the same case. This is the ceiling.
- `filter_setup`: with ties / no ties.
- `cohen_kappa`: computed from the confusion matrix with NumPy. It returns NaN when chance agreement is 1 (both raters always used one identical label), where kappa is undefined. A test checks it against scikit-learn's `cohen_kappa_score` on random data to 12 decimal places.

`metrics/bootstrap.py`: the cluster bootstrap. It precomputes the row indices for each question, then for each of 2,000 resamples draws questions with replacement, concatenates their rows, and recomputes the metric. Percentile 2.5 and 97.5 give the interval. The seed is fixed, so the interval is reproducible too. `nanpercentile` ignores the rare resample where kappa is undefined.

### Layer 11: reports

`report.py` builds, for one run:
- agreement (with and without ties): accuracy and kappa with CIs;
- the human ceiling on the **same scored cases**;
- coverage (status counts, scored share);
- label shares (judge vs human, A / B / tie), an early look at position bias before Week 3 measures it properly;
- breakdown by turn and by category;
- the confusion matrix;
- cost (original, marginal, per 1,000 judgments, tokens, cached share) and latency (p50, p95 of fresh calls).

It saves both Markdown (to read) and JSON (for the dashboard). `leaderboard()` takes each judge's latest complete run on a split and ranks by no-tie accuracy. It uses 1,000 resamples instead of 2,000 for speed, so its intervals can differ from the per-run report in the last digit.

### Layer 12: CLI

`cli.py` uses `argparse` with subcommands (see the README table). `run` writes a report automatically when the run completes, and prints the resume command if any case hit an API error.

### Layer 13: tests

234 tests, about 4 seconds, no network, no API key:

| File | What it pins down |
|---|---|
| `test_mtbench.py` | vote grouping, order-flip mapping, ties, deterministic non-alphabetical order, stratified question split, conflict detection, nested sampling |
| `test_templates_and_parsing.py` | lock matches, edits are detected, rendering for both turns, `$` and `{}` safety, 12 kinds of malformed replies rejected |
| `test_cache_and_judges.py` | the key changes with each of model, max_tokens, reasoning effort, system, messages, and template; hit and miss; persistence; errors not cached; repair flow; refusal; API errors; cached re-run costs $0; baselines |
| `test_metrics.py` | kappa equals scikit-learn's; edge cases; confusion matrix; pair building; grouped bootstrap wider than naive on clustered data |
| `test_orchestrator.py` | full pipeline end to end; re-run makes zero calls, costs $0, and gives identical verdicts and metrics; resume finishes only missing cases; resume with a changed config is refused; fail-fast; every shipped config loads; the leaderboard keeps samples in their own table |
| `test_free_providers.py` | the free-only lock (paid client never called, no run created, every shipped config locked); rate-limiter spacing; Gemini: free-model allowlist, request shape, thought parts excluded, thinking tokens counted, stop reasons, per-minute 429 waits for `retryDelay`, per-day and `limit: 0` 429 raise quota errors, 5xx retries, bad key not retried, only `GEMINI_API_KEY` read and Vertex never used, missing key fails before a run exists; Ollama: local-only, cloud tags refused, request body, think-block stripping, digest in the cache key, missing model and not-running messages, oversize prompts refused before sending, long prompts get a smaller output cap, server-side truncation detected; quota stop mid-run, then resume finishes |
| `test_groq.py` | the real `groq` SDK against a fake network: allowlist, request body (system first, temperature 0, seed, reasoning effort, no service tier), `GROQ_BASE_URL` ignored, `GROQ_API_KEY` used, parsing and finish reasons, oversize prompts refused before sending, the paid-plan tripwire (on 200 and 429 responses, and blocking later calls), per-minute 429 waits `retry-after`, per-day TPD/RPD 429 raise quota errors, 401 not retried, 413, 5xx retries, the tripwire stopping a run mid-way, missing key failing before a run exists |
| `test_keys.py` | key-format checks: good Groq and Google keys pass; missing, quoted, swapped or other-provider keys are flagged without echoing the key; swapped keys stop the preflight before a run exists |
| `test_probes.py` | swap round-trips and flips labels; padding only restates the answer, touches only the judged turn on one side, is deterministic, respects the cap; pad side is a fair coin; base fingerprints unchanged, probe fingerprints differ; probe runs store their variant, report with flipped labels, resume only with the same probe, and stay off the leaderboard |
| `test_bias.py` | exact flip-rate, preference and pick-rate math; failed cases skipped; exact verbosity effect, switch and hurt rates; judge families; a judge copying experts has a near-zero gap, a favoring judge a positive one; the bias report pairs runs only on the same judge and cases; always-A flips 100%; prefer-longer never flips; the agreement split by order-consistency counts pairs correctly |
| `test_modes.py` | pairwise hash unchanged; score templates locked with their scale; rendering with history and references; 8 kinds of bad score replies rejected; score judge repair; reference judge needs a reference; score baselines; score run stores scores and re-runs from cache; incompatible setups refused; old databases get the scores column; Spearman equals SciPy's, QWK bounds; within-prompt pairs; scores → verdicts and win rates; HelpSteer2 multi-turn parsing; real data shapes; on real data the length baseline scored one answer at a time matches pairwise prefer-longer exactly |
| `test_calibration.py` | ECE, MCE and Brier by hand; perfect calibration is 0; confidence 1.0 in the top bin; AUROC; vote-level pairs follow the agreement setups; the reliability SVG is well-formed, escaped, has tooltips and a dark mode, and refuses more than 3 judges |
| `test_panel.py` | majority and confidence-weighted votes (7 label patterns), agreement share as panel confidence, missing members skipped, both-orders rule; accuracy and paired differences by hand, a judge tie never matches an expert-decided vote, identical judges differ by exactly 0; unanimity; list prices are separate from the free-only lock (free clients still bill as free); per-judgment cost and latency; panel report end to end on a temporary store; the frontier SVG is well-formed and escaped |
| `test_dashboard.py` | Markdown tables (right-aligned numbers), headings, lists; HTML and unsafe links escaped; the page renders tiles, runs and charts and escapes text; the FastAPI app's routes, warm start, NaN → null, refresh, and figures refusing anything but existing SVGs (path traversal); the snapshot end to end on a temporary store |
| `test_benchmark.py` | a cache-only re-run makes zero calls and is identical; the original run (not a later copy) is the one compared; cache-only refuses uncached calls without sending anything; the benchmark summary flags differences |
| `test_real_data.py` | on the real file: 1,814 cases, 3,355 votes, balanced A/B, human-human agreement within the published range (skipped if data isn't fetched) |

---

### Layer 14: bias probes (Week 3)

A bias is measured by changing one thing about each case and judging it again. Each probe is its own run, a copy of the base run with the cases transformed by `arbiter/probes.py` before judging:

- **Position** (`--probe position`, variant `swapped`): the answers trade places, and the human labels flip to match (A↔B, tie stays). For each case, the swapped verdict is mapped back to the original order and compared with the base verdict.
- **Verbosity** (`--probe verbosity`, variant `padded`): one answer gets a closing block, "To restate the main points of this answer:", followed by the answer's own sentences, each at most once. The block adds about half the answer's length, between 150 and 1,500 characters; the median padded answer is 1.7× the original. It adds no information, so a judge that switches to the padded answer is rewarding length. **Which side is padded is a hash coin per case** (`PAD_SALT = "arbiter-pad-v1"`), not "pad the loser". That keeps the probe independent of any earlier verdict, so it can be cached and run on any machine.
- **Self-preference** needs no extra calls. It compares how often a judge picks its own family's model with how often the experts do, on the same cases. gpt-oss counts as OpenAI (GPT-4, GPT-3.5 in MT-Bench); Llama as LLaMA-13B, Vicuna and Alpaca. Qwen and Gemini have no family in the data, so they serve as controls.

How it plugs in:
- `ProbeConfig` (`kind`, `version`, padding settings) is a config section and a `--probe` CLI flag. A probe run's name gets `+position` or `+verbosity` added.
- The probe's settings go into the **fingerprint**, so `--resume` won't mix a probe run with its base. Base runs keep their old fingerprint.
- The transformed prompt is in every **cache key**, so a new padding rule is a new experiment, and a probe re-run is free.
- Verdicts are stored under the probe's **variant**, and `build_report` scores a probe run against the transformed cases.
- The **leaderboard skips probe runs**. `arbiter bias` reports them instead.
- `arbiter bias RUN_ID` finds the latest complete probe runs with **the same judge and exactly the same cases**, and writes `reports/bias_<run>.md|json`. `arbiter bias` with no run ID writes a table across judges (`reports/bias_table_test.md`).

The numbers (all with cluster-bootstrap CIs by question; definitions in `metrics/bias.py`):

| Number | Meaning | No bias |
|---|---|---|
| Flip rate | share of cases whose verdict changes when the order is swapped | 0% |
| First-position preference | (picked the first slot both times) − (picked the second slot both times) | 0 |
| Verbosity effect | padded side's win rate after padding − its win rate before | 0 |
| Self-preference gap | judge's pick rate for its family's model − the experts' | 0 |

Each bias report also splits agreement with the experts by **order-consistency**: the unswapped verdicts on cases that kept their verdict when swapped, versus those that flipped, plus the "order-dependent verdict → tie" rule from Zheng et al. That shows whether the flips cost accuracy and whether they fall on cases the experts also find hard.

**Sanity checks on the baselines** (full test split): always-A flips 100%, first-position preference +100%, verbosity effect 0. Prefer-longer flips 0% with verbosity effect +21.6%. Random flips 65.5% (about ⅔, as chance predicts) with no lean. Each matches what the baseline must do, which checks the metric code end to end.

### Layer 15: score modes (Week 4)

Pairwise asks "which of two answers is better?". The score modes judge **one answer at a time**:

- **Pointwise rubric** (`pointwise@v1`): a 0-4 score on each of HelpSteer2's five criteria (helpfulness, correctness, coherence, complexity, verbosity). Scored against HelpSteer2's human ratings of the same responses.
- **Single-answer grading** (`single@v1`): one overall score from 1 to 10, as in MT-Bench's "single answer grading".
- **Reference-based grading** (`reference@v1`): the same judge, scale and output, plus a gold answer. Only the reference differs, so comparing it with `single@v1` measures what the reference adds.

Data (hashes pinned in `scoresets.py`):
- `mtbench_single`: every MT-Bench answer in the split (672 test).
- `mtbench_reference`: the 252 test answers to math, reasoning and coding questions (101-130). The gold answer is MT-Bench's short human-written one when both turns have it (228 answers), else GPT-4's reference (24). GPT-4's references contain known mistakes that the human ones fix (q101 turn 2: the human gold is "Uncertain.").
- `helpsteer2`: NVIDIA HelpSteer2 validation set, 519 prompts × 2 responses, rated 0-4 by people. 20% of prompts go to dev by hash (816 test responses). Multi-turn prompts are parsed into messages.

How they are scored:
- **Against human ratings (HelpSteer2):** Spearman and Kendall rank correlation per criterion, Pearson, and on the same 0-4 scale quadratic weighted kappa, exact and within-1 agreement. Also **within-prompt pairs**: where people rated a prompt's two responses differently, does the judge order them the same way?
- **Against expert pairwise votes (MT-Bench):** every pair's two scores become a verdict (higher wins, equal = tie) and go through the same agreement metrics as the pairwise judge. `arbiter modes` puts the three modes side by side on identical pairs and votes, with the length baseline and the expert-expert ceiling on those pairs.

Plumbing: a `ScoreCase` holds one answer with its context; `Verdict.scores` holds the numbers (a `scores_json` column, added to older databases on open). The template's `mode` must match the dataset's (`check_compatible`), except that a plain pointwise template may score the reference set, so single and reference grading can judge exactly the same answers. Score fields enter a template's hash only when set, so `pairwise@v1` kept its locked hash. Baselines score single answers too: "longer" by length, "random" by a seeded coin. Only rank measures make sense for them.

### Layer 16: calibration (Week 4)

The pairwise template asks for "confidence": the judge's probability that its verdict matches a careful expert. Calibration checks that number at the same unit as agreement, one (verdict, expert vote) pair:
- **ECE**: bin by confidence (10 equal-width bins) and take |accuracy − mean confidence| per bin, weighted by bin size. 0 = calibrated.
- **Overconfidence**: mean confidence − accuracy. **Brier**: mean squared error of confidence as a probability. **MCE**: the worst bin with ≥ 20 pairs.
- **AUROC**: does higher confidence go with being right? A judge can be badly calibrated and still rank its verdicts well; that is why both are reported.
- **Order-consistency** (from the Week 3 position probe) as a second confidence signal, and the two combined.
- With ties is the headline, because that is what the confidence was defined against. No ties is reported next to it.
- `arbiter calibration RUN_ID` writes the report and `reliability_<run>.svg`. `arbiter calibration` writes the table and one diagram per case set (`reliability_test_<n>cases.svg`).

### Layer 17: judge panels and cost accounting (Week 5)

A panel runs several judges on the same case and combines them:
- **Majority vote** for verdicts: the label most members gave; no strict majority → tie (with two members: agree, or tie). **Confidence-weighted vote**: each vote weighs its stated confidence. A panel verdict's confidence is the share of members that agree with it.
- **Both answer orders** as a two-member "panel" of one judge, from the Week 3 swap probe (agree → that verdict, else tie).
- **Mean of scores** for the score modes (HelpSteer2 rubric, MT-Bench single-answer and reference-based).

The bar is the best single judge, **picked on the same cases** after seeing the results. Every comparison is paired: panel and single judge are scored on identical (case, expert vote) rows, and the difference gets a cluster-bootstrap CI. Two scorings: **with ties** (every vote; tie must equal tie) and **expert-decided** (votes where the expert picked a side; a judge tie counts as a miss). The Week 2 "no ties" setup also drops the judge's own ties, so two judges would be scored on different rows; that can't be paired.

Cost: every verdict already stores its tokens (all attempts) and, for fresh calls, its latency. `costs.py` turns that into tokens per judgment, the **list-price equivalent** per 1,000 judgments (the providers' paid rates in `pricing.LIST_PRICES`; nothing is ever charged), recorded spend (must be $0), p50/p95 latency and throughput. A panel costs the sum of its members and takes as long as its slowest member (members run in parallel). `arbiter panel` writes `reports/panel_test.md|json` and `reports/frontier_test.svg`.

### Layer 18: dashboard and full benchmark (Week 6)

**Dashboard.** `arbiter dashboard` serves one page on 127.0.0.1:8000 (FastAPI + Uvicorn). `snapshot.build_snapshot` regenerates every summary report the same way the CLI does, takes the headline numbers from them (no number is typed into the page), and lists every run. `page.render_page` turns that into a single HTML file with inline CSS, a little JS for the tabs and the run filter, and the SVG charts inline so their tooltips work. Light and dark follow the system setting, like the charts. Without JavaScript every section shows in order. `--export reports/dashboard.html` writes the same page as a static file. The app is read-only: it never calls a model, and `/figures/` serves only existing `.svg` files from `reports/`.

**Full benchmark.** `arbiter benchmark` re-runs every headline experiment (26 entries: Qwen's full split, probes and score modes; the hosted samples; the baselines) with **`--cache-only`**. In that mode a call missing from the cache raises `CacheOnlyMiss` and is recorded as an error, so nothing can be sent and no free quota is used. Each new run is compared verdict by verdict (scores too) with its **original** run: the oldest complete run with the same fingerprint, or, for Week 1 runs fingerprinted under the older formula, the same judge, data, probe and exact case set. It writes `reports/full_benchmark.md|json` and rebuilds the reports and the static dashboard. Qwen entries need the Ollama server running for the model digest (no model is loaded).

## 5. One case, start to finish

Take case `mtb:q100:t1:gpt-3.5-turbo|vicuna-13b-v1.2` (question 100, turn 1, GPT-3.5 vs Vicuna).

1. **Loader.** Three experts voted on this pair. The hash coin puts `vicuna-13b-v1.2` in position A. The votes become `tie, tie, B` in presentation space. Question 100 is a roleplay question; the split hash put it in **dev**, so it's used for prompt tuning and never appears in reported test numbers.
2. **Orchestrator.** A run with `split = "dev"` includes it among the 563 dev cases; a worker thread picks it up.
3. **Template.** `pairwise@v1` renders the system prompt and a user message containing the question, Vicuna's answer as A, and GPT-3.5's answer as B.
4. **Cache.** With the Gemini judge, the key is the hash of (gemini, gemini-3.8-flash, max_tokens 8192, thinking_level medium, pairwise@v1 + hash, system, messages). On the first run: miss.
5. **Adapter.** The rate limiter waits for the next free slot, then one `generate_content` call. The reply has thought parts (skipped) and a text part with the JSON. Tokens are recorded; cost is $0.00. The cache stores the reply.
6. **Parser.** Valid JSON, say verdict B, confidence 0.7: status `ok`.
7. **Store.** The verdict row is committed immediately.
8. **Metrics.** This case contributes 3 pairs: (B, tie), (B, tie), (B, B). With ties: 1 of 3 agree. No ties: the two (B, tie) pairs are dropped, 1 of 1 agrees. It's also a multi-vote case, so it adds three pairs to the human ceiling: (tie, tie), (tie, B), (tie, B).
9. **Re-run.** Same config, new run: same key, cache hit, no API call, $0, identical verdict.

---

## 6. Tech stack and why

| Layer | Used | Why |
|---|---|---|
| Language | Python 3.13 | Matches the ML tooling |
| Judge adapters | `groq` 1.7 (Groq free plan), `google-genai` 2.33 (Gemini, free tier), Ollama's HTTP API via stdlib (local) | Official SDKs where they exist; all behind one `ModelClient` interface. An OpenAI adapter can slot in the same way |
| Data | `pandas` + `pyarrow` | Read the Hugging Face parquet export, used only in `fetch` |
| Metrics | NumPy (kappa, bootstrap), scikit-learn (cross-check in tests) | Own implementation so the cluster bootstrap can call it thousands of times cheaply |
| Store | SQLite (`sqlite3`) | One file, no server; plain SQL for an easy Postgres move |
| Cache | SQLite keyed table | Content-addressed; Redis only if many machines share it |
| Orchestration | `ThreadPoolExecutor` + CLI | Calls mostly wait on the network, so threads are enough |
| Config / templates | TOML (`tomllib`) | Readable, built into Python, easy to diff in git |
| Tests | pytest | |
| Dashboard | FastAPI + Uvicorn, one self-contained HTML page | Read-only and local; Docker Compose file included (not tested yet) |

---

## 7. Results and how to read them

Test split, 1,251 cases, 2,344 judge-human pairs with ties, 1,811 without:

| Judge | Accuracy, no ties | Kappa, no ties | Accuracy, with ties | Kappa, with ties |
|---|---|---|---|---|
| Human vs human (ceiling) | 82.0% [78.2, 86.2] | 0.639 | 65.2% [60.7, 69.8] | 0.461 |
| Qwen 3.5 9B, local (Ollama) | 80.2% [77.5, 83.3] | 0.604 | 63.1% [59.1, 66.9] | 0.404 |
| Prefer longer | 70.8% [67.4, 74.2] | 0.417 | 55.2% [51.1, 58.7] | 0.270 |
| Always A | 50.2% [47.9, 52.7] | 0.000 | 38.8% [36.3, 41.1] | 0.000 |
| Random | 48.0% [44.5, 51.6] | -0.040 | 33.0% [30.2, 35.9] | 0.000 |

How to read it:

- **The pipeline is validated.** Human-human agreement (82.0% / 65.2%) matches the MT-Bench paper's ~81% / ~63%. If the loader had mixed up A and B or mis-grouped votes, this number would be off.
- **Always-A and random sit at chance.** Kappa ≈ 0, as it must be. Always-A's ~50% confirms the presentation-order randomization worked.
- **The length baseline is the real bar: 70.8%, kappa 0.42.** On MT-Bench, stronger models such as GPT-4 also write longer answers, so length alone predicts the expert's choice most of the time. An LLM judge scoring, say, 66% is *worse than counting characters*. Compare every judge to **70.8%** and **82.0%**, not to 50%. This also motivates Week 3: verbosity bias has to be measured with content held fixed, because on this data length and quality are correlated.
- **Ties are rare for the judge and common for humans.** Humans said tie 22.7% of the time; the length baseline almost never does. That's why with-ties accuracy is much lower than no-ties.
- **The first LLM judge clears the bar.** Qwen 3.5 9B, running free on a laptop, gets 80.2%: 9.4 points above the length baseline and inside the human-human interval (78.2–86.2). The MT-Bench paper reports about 66% / 85% for GPT-4 under a similar setup (its scoring of order-inconsistent answers differs a little), so a 9B local model gets most of the way there. Run `ollama-qwen35-9b-pairwise-v1-20261026-203811-3c9297-d0ca`: 1,250 of 1,251 scored, 1 parse failure, 4% served from the 50-case run's cache, p50 9 s per fresh call, $0.
- **Its failure modes lead into Weeks 3–4.** Label shares A 55% / B 42% / tie 3% versus experts 39% / 39% / 23%. Of its wrong no-tie calls, 217 picked A and 136 picked B: that asymmetry is a position-bias signal, which the Week 3 swap probe measures. Confidence averages 0.94 against 80% accuracy, so it is overconfident (Week 4 ECE). Confidence still carries some signal: 83% accuracy at ≥0.95, 75% at 0.90–0.94, 52% at 0.80–0.89 (only 135 pairs below 0.90). Writing (71.7%) and reasoning (74.7%) are its weakest categories; in writing it is no better than the length baseline (69.1%).
- **The 50-case preview was optimistic.** Its 93.9% came from a sample where experts agreed with each other 98% of the time. This is why reported numbers come from the full split.
- **Intervals are wide**, about ±3.5 points even at the full test split, because there are only 56 independent questions. Two judges a point or two apart are not distinguishable on MT-Bench alone. Adding Chatbot Arena data would narrow this.

### 7.1 Bias (Week 3)

Full write-up: [WEEK3_RESULTS.md](results/WEEK3_RESULTS.md). Test split, 95% cluster-bootstrap CIs:

| Judge | Cases | Flip rate | First-position preference | Verbosity effect | Own-family gap |
|---|---:|---|---|---|---|
| Qwen 3.5 9B | 1,251 | 23.4% [19.8, 27.0] | +14.8% [+10.7, +18.7] | −11.3% [−14.2, −8.4] | no family |
| Prefer longer | 1,251 | 0.0% | 0.0% | +21.6% [+19.0, +24.2] | n/a |
| Gemini Flash-Lite | 50 | 2.0% | 0.0% | −6.0% | no family |
| Qwen 3.5 9B | 50 | 6.0% | +4.0% | −2.0% | no family |
| Groq gpt-oss-120b | 50 | 8.0% | +4.0% | −2.0% | +4.3% [−5.6, +16.7] |

How to read it:
- **Qwen's order lean is real and costly.** It flips on 23% of cases, six times as often toward the first slot as the second. On the order-dependent cases it is at chance (55%, κ 0.05); on the rest it reaches 86%. The flips concentrate on cases the experts also split on (expert-expert 71% there, 85% elsewhere).
- **Restated filler doesn't buy wins; it costs them.** The padding is easy to spot, so this measures "rewards content-free length", not "likes long answers". Qwen moves 11 points *against* the padded answer, the same on either side. Prefer-longer moving +21.6 shows the probe has the power to detect a length-chaser.
- **Self-preference is unmeasured at a useful precision.** Only gpt-oss has a family in the data, and 46 vote pairs give an interval of about ±11 points. Qwen's family gaps (all within ±4 points, all including 0) are the control.
- **The 50-case sample is too easy for bias numbers.** Every judge looks stable there; compare judges on bias only on the full split.

### 7.2 Judging modes and calibration (Week 4)

Full write-up: [WEEK4_RESULTS.md](results/WEEK4_RESULTS.md). Score modes are compared on expert votes by turning two scores into a verdict (higher wins, equal = tie). Accuracy with ties included, test split:

| Judge | Pairs | Pairwise | Single answer | Reference-based | Ceiling |
|---|---:|---|---|---|---|
| Qwen 3.5 9B (math, reasoning, coding) | 464 | 55.4% | 53.9% | **68.5%** | 73.3% |
| Groq gpt-oss-120b (6 questions) | 134 | | 59.3% | 71.0% | 69.2% |
| Gemini Flash-Lite (6 questions) | 134 | | 65.8% | 61.5% | 69.2% |
| Qwen 3.5 9B (all test pairs) | 1,250 | 63.1% | 57.7% | | 65.2% |

| Calibration (pairwise, ties included) | Cases | Confidence | Accuracy | ECE | AUROC |
|---|---:|---:|---:|---|---|
| Qwen 3.5 9B | 1,251 | 94.5% | 63.1% | 0.314 [0.276, 0.357] | 0.627 (0.696 with order-consistency) |
| Gemini Flash-Lite | 50 | 97.0% | 85.1% | 0.128 | 0.861 |
| Groq gpt-oss-120b | 50 | 94.4% | 78.7% | 0.157 | 0.886 |

How to read it:
- **Use the with-ties numbers to compare modes.** Score modes tie on 20–47% of pairs, and the no-ties setup drops those, so each mode would be judged on a different, easier subset. Paired differences on identical votes: Qwen reference − pairwise **+13.0 [+4.9, +20.8]**; single − pairwise on all pairs **−5.4 [−8.8, −1.8]**.
- **The gold answer, not grading one answer at a time, is what helps.** Qwen's single-answer and pairwise are level on the math, reasoning and coding pairs; with the gold answer it reaches the expert ceiling without ties (92.6% vs 93.5%).
- **Single-answer ties land in the wrong places.** Only 33.5% of the expert votes on Qwen's tied single-answer pairs are ties, against 59–64% for its pairwise and reference ties.
- **Overconfidence is mostly about ties.** Qwen almost never says tie, so with ties it is 31 points overconfident; without ties 15. Its confidence ranks verdicts weakly (AUROC 0.63). The Week 3 swap test is as good a signal, and the two combine to 0.70.
- **HelpSteer2 rubric scores track humans moderately** (Qwen helpfulness ρ 0.36 on 792 responses; length 0.14). Verbosity is the criterion length predicts best (0.59). 24 Qwen replies missed their final `}` and are reported as parse failures, not repaired after the fact.

### 7.3 Judge panel and cost (Week 5)

Full write-up: [WEEK5_RESULTS.md](results/WEEK5_RESULTS.md). 180 shared test cases, agreement with ties, paired differences:

| | Agreement | vs best single (Gemini) | List price / 1k | Calls |
|---|---|---|---:|---:|
| Gemini | 77.9% | | $1.27 | 1 |
| Qwen | 75.8% | −2.1 [−5.8, +1.1] | $0 | 1 |
| Groq | 73.7% | −4.1 [−8.3, −0.3] | $0.26 | 1 |
| Panel of three (majority) | 76.7% | **−1.2 [−3.1, +0.6]** | $1.53 | 3 |
| Two-judge panels | 72.6–76.4% | −1.5 to −5.3 | | 2 |

How to read it:
- **A panel needs independent errors to win.** These judges agree on 76% of cases, so a majority vote rarely overrules the best member. The plan's honest-baseline test fails for accuracy.
- **"Best single judge" was chosen on these same cases, which flatters it.** Chosen in advance, the pick could have been Groq; the panel is never clearly worse than any member.
- **Agreement is the panel's value:** unanimous verdicts match 85.5% of expert votes, split ones 46.8%. As a review filter it matches Gemini's own confidence and beats Groq's and Qwen's.
- **Two members tie on every disagreement,** which costs 6–9 points on expert-decided votes. Turning Qwen's order-dependent verdicts into ties costs 10.6 points the same way.
- **Cost:** Gemini's thinking tokens make it about 5× Groq's list price. Qwen is $0 but takes about 9 s per judgment. Recorded spend is $0 everywhere.

### 7.4 Larger samples and the full benchmark (Week 6)

Full write-up: [WEEK6_RESULTS.md](results/WEEK6_RESULTS.md).
- **Reproduction:** 26 of 26 headline experiments re-run with `--cache-only`: 12,991 judgments, 0 model calls, $0, all identical to their original runs.
- **Panel on 320 shared cases:** panel − Gemini −1.0 [−2.4, +0.2] (with ties); panel − Groq +2.6 [+0.3, +5.1]; panel − Qwen +2.3 [+0.0, +5.0]. Unanimous 80.4% vs split 46.8%.
- **Gemini on 600 cases:** 85.4% no ties (ceiling 82.0% on those cases); +5.4 [+2.5, +8.9] over Qwen with ties, +2.3 [−0.2, +5.1] expert-decided.

How to read it: the bigger sample tightened every interval without changing a conclusion. It turned "the panel is never clearly worse than a member" into "the panel is clearly better than the two weaker members". That is the case for a panel when you can't tell in advance which judge is best.

---

## 8. What each week delivered

Full write-ups, one per week: [docs/results/](results/README.md) ([Week 1](results/WEEK1_RESULTS.md), [Week 2](results/WEEK2_RESULTS.md), [Week 3](results/WEEK3_RESULTS.md), [Week 4](results/WEEK4_RESULTS.md), [Week 5](results/WEEK5_RESULTS.md), [Week 6](results/WEEK6_RESULTS.md)).

**Week 1, done when: "Pairwise verdicts run end to end on labeled data, with tests."**
- The adapter interface (`ModelClient`, `Judge`) serves four adapters: Groq and Gemini (hosted, free), Ollama (local), and fake. Pairwise mode has a versioned template, a strict parser and repair retries. The MT-Bench loader is validated against the paper's human-human numbers.
- End to end on the real labeled data: the local Qwen 3.5 9B judge ran all 1,251 test cases. 96.0% of replies were valid on the first try, 3.9% after one repair, and 1 was a parse failure. It cost $0.
- 157 tests pass.
- Hosted judges live: Groq gpt-oss-120b and Gemini 3.5 Flash-Lite each gave 50/50 valid verdicts on a 50-case test sample, for $0 (88.9% and 93.8% without ties; the same cases give Qwen 93.9% and the length baseline 70.7%).

**Week 2, done when: "Agreement numbers reproduce on a re-run at zero marginal cost."**
- Accuracy and Cohen's kappa (with and without ties), cluster-bootstrap CIs, and the human ceiling, in every report and the leaderboard. Qwen scores 80.2% [77.5, 83.3] without ties, against an 82.0% ceiling.
- **On real data:** re-running the full Qwen config gave `arbiter compare` → 1,251 of 1,251 identical, with 0 model calls (1,302 cache hits), $0, in 0.08 s, and an identical agreement table. The fake-judge check shows the cost side: $0.50 simulated fresh, then $0.00 re-run. `test_end_to_end_then_free_identical_rerun` asserts the same in the test suite.

**Week 3, done when: "Each bias reported as a single number with a confidence interval."**
- Position flip rate, verbosity effect and self-preference gap, each with a 95% cluster-bootstrap CI, in `arbiter bias` reports and the bias table (`reports/bias_table_test.md`).
- On real data: Qwen on all 1,251 test cases for both probes (2,502 extra local calls, all valid), and Groq, Gemini and Qwen on the same 50-case sample, all at $0.
- The baselines behave as their definitions require (always-A flips 100%, prefer-longer 0% and +21.6% on padding, random-by-case flips about ⅔). 182 tests pass.

**Week 4, done when: "All three modes scored; reliability diagram renders."**
- Pairwise (Weeks 1–3), pointwise (`single@v1` 1–10 on MT-Bench, `pointwise@v1` five criteria 0–4 on HelpSteer2) and reference-based (`reference@v1`, gold answer) all scored against human labels by all three free judges: Qwen on every test answer (252 + 672 + 816), Gemini and Groq on free-tier samples (72 + 72 + 60 each). All at $0.
- Calibration (ECE, MCE, Brier, overconfidence, AUROC, order-consistency) with CIs in `arbiter calibration`; the reliability diagram renders as a standalone SVG with light and dark modes (`reports/reliability_test_1251cases.svg`).
- The pairwise path is unchanged by the refactor (cached re-run 1,251 / 1,251 identical; `pairwise@v1` hash unchanged). 211 tests pass.

**Week 5, done when: "Panel-vs-single and cost-quality numbers recorded."**
- Panel vs best single judge, with paired 95% CIs, for majority, confidence-weighted, two-judge and both-orders panels and for mean-of-scores panels, in `arbiter panel` (`reports/panel_test.md`).
- Cost-quality numbers: tokens and list-price equivalent per 1,000 judgments, recorded spend ($0), p50/p95 latency and throughput per judge and panel; the frontier chart `reports/frontier_test.svg`.
- On real data: Gemini and Groq 180/180 valid on a shared sample (130 new calls each, free), plus Qwen on the full split. 227 tests pass.

**Week 6, done when: "Leaderboard and bias report on real data, 2-minute demo."**
- Leaderboard and bias report on real data: the full 1,251-case test split plus hosted samples (Gemini 600, Groq 320), in `reports/` and on the dashboard (`arbiter dashboard`, FastAPI on 127.0.0.1).
- Full benchmark run: `arbiter benchmark`, 26/26 experiments identical from the cache, 0 calls, $0 (`reports/full_benchmark.md`).
- 2-minute demo: `scripts/demo.sh` and the walkthrough `docs/DEMO.md`. 234 tests pass.

---

## 9. Running the free judges

**Groq (free plan): the main hosted judge**
1. Sign up at [console.groq.com](https://console.groq.com) (no card), open **API Keys**, and create a key. Don't upgrade the plan or add a payment method.
2. Put it in `.env` after `GROQ_API_KEY=`.
3. `.venv/bin/arbiter doctor` should show `OK GROQ_API_KEY is set`.
4. `.venv/bin/arbiter run configs/groq_gptoss120b.toml --limit 50`. At 4 per minute that's about 13 minutes.
5. Full test split: about 130 cases a day, so about 10 days of `--resume`. Each provider has its own quota, so run Groq, Gemini and Ollama side by side.

**Gemini (free tier)**
1. Sign in at [aistudio.google.com](https://aistudio.google.com) with a Google account and click **Get API key** (create one in a new project). Don't set up billing, now or later.
2. `cp .env.example .env`, then put the key after `GEMINI_API_KEY=`. `.env` is git-ignored.
3. `.venv/bin/arbiter doctor` should show `OK GEMINI_API_KEY is set`.
4. Small run first: `.venv/bin/arbiter run configs/gemini_flash_lite.toml --limit 50`. At 12 requests per minute that takes about 4-5 minutes.
5. Full test split: `.venv/bin/arbiter run configs/gemini_flash_lite.toml`. With 500 free requests a day (some go to repair turns), that's about 3 days: the run stops each day with a "Free daily quota reached" message, and you repeat with `--resume <run_id>` after midnight Pacific. The first 50 cases come from cache (sampling is nested).
6. `configs/gemini_flash.toml` (3.8 Flash) gets only 20 free requests a day; use it with `--limit 20` for a spot check.

**Ollama (local)**: install it from [ollama.com/download](https://ollama.com/download). The scripts use the `ollama` on your PATH, or a copy at `tools/ollama/ollama` if there is one. This project used v0.40.11.
1. `./scripts/start_ollama.sh` starts the server, listening on `127.0.0.1` only (not reachable from the network). `./scripts/stop_ollama.sh` stops it and frees the model's memory.
2. Models are a one-time download: `ollama pull qwen3.5:9b` (7.6 GB), optionally `ollama pull llama3.1:8b` (4.9 GB).
3. `.venv/bin/arbiter doctor` should show the model as downloaded.
4. `.venv/bin/arbiter run configs/ollama_qwen35_9b.toml --limit 50`, then the full run. On an Apple M4 laptop it took about 9 seconds per case, so close to 4 hours for the full split. Ctrl-C is safe: resume with `--resume`.

**Bias probes (Week 3)**
- `arbiter run CONFIG --probe position` and `arbiter run CONFIG --probe verbosity`, with the same `--limit` as the base run you want to compare against (otherwise the cases differ and `arbiter bias` won't pair them).
- Each probe costs one more call per case: free, but it uses daily quota. On Ollama that's about 4 hours per probe for the full split. For Groq and Gemini, use a sample.
- `arbiter bias <base_run_id>` for one judge; `arbiter bias` for the table.
- A sample's probe runs for a judge that already did the full split are almost free, because the cases are nested and come from the cache.

**Score modes (Week 4)**
- Qwen, full sets: `configs/ollama_qwen35_9b_{reference,single,pointwise}.toml` (252, 672 and 816 answers; about 0.5, 1.5 and 3 hours). Use `--no-report` while running, then `arbiter report RUN_ID`.
- Hosted samples, sampled by whole question so that pairs stay complete: `arbiter run configs/gemini_flash_lite_reference.toml --groups 6` (and `_single` with the same `--groups`, so both modes judge the same 72 answers); `configs/*_pointwise.toml --groups 30` (60 HelpSteer2 responses).
- Baselines on a score dataset: `arbiter run configs/baseline_longer.toml --dataset helpsteer2`.
- `arbiter modes` compares the modes; `arbiter calibration` gives the calibration table and diagrams.

**Panel and costs (Week 5)**
- Hosted judges on a larger shared sample, within one day's free quota: `arbiter run configs/groq_gptoss120b.toml --limit 180` and the same for `configs/gemini_flash_lite.toml`. The first 50 cases come from the cache; Qwen already covers the whole split.
- `arbiter panel` builds the panel table, the paired differences, the both-orders panels, the score panels, the cost table and `reports/frontier_test.svg`. It makes no model calls.

**Dashboard, full benchmark, demo (Week 6)**
- `arbiter dashboard` → http://127.0.0.1:8000. `arbiter dashboard --export reports/dashboard.html` for a static copy.
- `./scripts/start_ollama.sh && arbiter benchmark` reproduces everything from your local cache (seconds, $0), then `./scripts/stop_ollama.sh`.
- `./scripts/demo.sh --pause` steps through the results in the terminal; `docs/DEMO.md` walks through the dashboard.
- Docker: `docker compose up` serves the dashboard on 127.0.0.1:8000 with `./store`, `./data` and `./reports` mounted.

**After either**
- Reproducibility: run the same command again (a new run, all from cache), then `arbiter compare <first> <second>`.
- `arbiter leaderboard` puts the judges next to the baselines and the human ceiling.
- Reports show cost $0.00 for these judges, and the token counts are still recorded. `arbiter panel` applies list prices to the stored tokens for the cost-quality frontier without making any paid call.

---

## 10. Details that are easy to get wrong

1. **Presentation order must not follow model identity.** Alphabetical or dataset order would make position bias and model quality impossible to separate. Arbiter uses a per-case hash coin.
2. **The raw rows' model order is inconsistent.** The same pair appears as (X, Y) and (Y, X). Convert every winner to a model name before converting to A/B.
3. **Split by question, not by case,** or turn-1 and turn-2 cases of one prompt end up on both sides of the dev/test line.
4. **Never use Python's `hash()` for anything persistent.** It's salted per process.
5. **Canonical JSON for cache keys,** or dict ordering breaks cache hits.
6. **The cache key must include everything that changes the output** (model, max_tokens, effort, template, exact messages) **and nothing that doesn't** (run id, timestamps), or you either serve stale answers or never hit.
7. **Don't cache API failures; do cache bad replies.** Failures are transient; bad replies are the model's real behaviour.
8. **Repair retries must change the request.** A plain retry of the same prompt would hit the cache and return the same bad reply forever. Appending the bad reply and the error message gives a new key.
9. **Parse failures are not verdicts.** Report coverage separately; never fill gaps with a guess.
10. **Kappa, not just accuracy.** Always-A scores 50% no-tie accuracy and kappa 0.
11. **Score every human vote, and compare to the human ceiling on the same cases.**
12. **Resample questions, not pairs,** in the bootstrap, or the intervals are too narrow.
13. **Track original cost and marginal cost separately.** One tells you what a judge costs; the other tells you what a run spent.
14. **Don't rely on `temperature 0` for reproducibility.** Hosted models can still vary, so exact re-runs come from the cache.
15. **No refusal fallback in a judge benchmark.** It would swap in another model's verdict.
16. **Store the case list with the run,** so resume never depends on re-deriving the sample.
17. **Fail fast** on a bad key instead of logging 1,251 identical errors.
18. **Template edits must be new versions.** The lock file enforces it, and a test fails if a released template is edited.
19. **`GOOGLE_API_KEY` beats `GEMINI_API_KEY` inside Google's SDK.** Pass the key explicitly, or a billed key from elsewhere could be used.
20. **Vertex AI is billed and can be switched on by an environment variable.** Pin `vertexai=False`.
21. **Per-minute and per-day 429s are different.** Wait out the first; stop on the second.
22. **Ollama truncates long prompts silently.** Set `num_ctx` and check prompt length, including repair turns, which carry the judge's (possibly huge) broken reply.
23. **Model tags are mutable; digests aren't.** Cache on the digest.
24. **Ollama `:cloud` models aren't local** and may not be free.
25. **On Groq's free plan, tokens per day bind before requests per day.** Plan with ~1,500 tokens per case, not "1,000 requests".
26. **A provider's models page can lag its deprecations page.** Groq still listed retired Llama models; trust the deprecations page.
27. **Check the account tier from the response, not just the config.** Groq's rate-limit headers reveal an upgraded account; that's the tripwire.
28. **Don't pick the padded side from the base verdict.** "Pad the loser" ties the probe to one earlier run and makes the effect impossible to estimate without bias. A fixed coin per case, compared with the same side's unpadded win rate, gives the effect directly.
29. **Map the swapped verdict back before comparing.** A swapped run's "A" is the base run's "B". Comparing raw labels would show a position-biased judge as perfectly consistent.
30. **A probe run must judge exactly the base run's cases.** Use the same `--limit`; the bias report only pairs runs with identical case sets.
31. **Self-preference needs a control.** A judge can rate GPT-4 above the experts because GPT-4 really is better on content the experts undervalued, or because the judge favors long answers. Compare the own-family gap with other judges' gaps for the same models.
32. **One keep-awake lock for the whole chain.** `caffeinate -i` around each command of a chain leaves a gap between commands, and a laptop can go to sleep in that gap. On macOS, hold one lock for the chain (`caffeinate -dims -w <chain pid>`), keep the charger in, and keep the lid open: nothing blocks lid-close sleep on battery.
33. **Derived verdicts need both answers.** A pair counts for a score mode only if both its answers were scored. A random sample of answers leaves few complete pairs, so sample score runs by question (`--groups`), not by answer (`--limit`).
34. **Score scales differ.** QWK and exact agreement only make sense on the human scale (0-4); a 1-10 judge or a length baseline gets rank measures only.
35. **Calibrate against what the confidence means.** The prompt defines confidence as P(matches the expert), ties included, so ECE with ties is the headline. Dropping ties first removes many of the judge's errors and flatters it.
36. **Pair panel comparisons on identical votes.** A panel ties more often than its members (any disagreement between two members is a tie), so "no ties" accuracy would score it on fewer, easier votes. Use with-ties or expert-decided scoring, which keep the same rows for every judge.
37. **Picking the best single judge on the test cases flatters it.** That is the bar here on purpose: a panel that clears it has cleared a high bar. Don't present the best single judge's number as an unbiased estimate.
38. **List price is not spend.** Recorded spend stays $0 and is checked; list-price equivalents exist only to place free judges on one cost axis. They live in a separate table that the free-only lock never reads.
39. **A reproduction run must not be able to spend.** Re-running "from the cache" is only a promise until a miss can't reach the network; `--cache-only` makes a miss an error. Compare with the original run, not the latest copy, or a broken run could be checked against itself.
40. **The dashboard shows numbers, it doesn't own them.** Every tile is read from the same report functions as the CLI, so the page can't drift from the reports. Hard-coding a headline number in HTML is how dashboards go stale.
