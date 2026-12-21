# Arbiter

**Can an LLM judge be trusted?** Arbiter runs LLM judges over model outputs and measures how far they can be trusted. It checks agreement with human experts; position, verbosity and self-preference bias; calibration of the judge's stated confidence; three judging modes (pairwise, rubric, gold answer); and whether a panel of judges beats the best single one. It also tracks what each judge costs.

Every number comes from real human-labeled data: 1,251 MT-Bench test cases with expert votes, plus HelpSteer2 human ratings. Each comes with a 95% cluster-bootstrap confidence interval and next to honest baselines. Everything ran on **free judges only**: gpt-oss-120b on Groq's free plan, Gemini 3.5 Flash-Lite on Google's free tier, and Qwen 3.5 9B running locally. **Total spend: $0.00.**

![Arbiter dashboard](docs/img/dashboard.png)

## What it found

| Question | Answer | Where |
|---|---|---|
| Does a free local judge agree with experts? | **Yes, almost as often as experts agree with each other:** Qwen 3.5 9B 80.2% [77.5, 83.3] against 81.9% (no ties). Picking the longer answer already gets 70.8%, so that is the bar, not 50%. | [Week 2](docs/results/WEEK2_RESULTS.md) |
| Is the verdict stable when the answers swap places? | **No:** it changes in 23.4% [19.8, 27.0] of cases, mostly toward the answer shown first, and on those cases it is at chance. | [Week 3](docs/results/WEEK3_RESULTS.md) |
| Does padding an answer buy a win? | **No:** restated filler *costs* the padded answer 11.3 points [−14.2, −8.4]. A length-only baseline gains 21.6 from the same padding. | [Week 3](docs/results/WEEK3_RESULTS.md) |
| Does a gold answer help? | **Yes, by 13.0 points [+4.9, +20.8]** on math, reasoning and coding, which brings Qwen to the experts' own level. Scoring one answer at a time instead costs 5.4 points. | [Week 4](docs/results/WEEK4_RESULTS.md) |
| Can you trust the stated confidence? | **Not as stated:** 94.5% confidence for 63.1% accuracy, ECE 0.314 [0.276, 0.357]. Whether the verdict survives a swap is as informative, and the two combine. | [Week 4](docs/results/WEEK4_RESULTS.md) |
| Does a panel of judges beat the best one? | **No:** −1.0 point [−2.4, +0.2] on 320 shared cases, at 1.2× the cost and 3× the calls. It does beat the two weaker judges (+2.3 and +2.6), and where all three agree they match the experts 80.4% of the time against 46.8% where they split. That makes the panel a good way to choose what to send to a human. | [Weeks 5–6](docs/results/WEEK6_RESULTS.md) |
| Does it reproduce? | **Yes:** all 26 headline experiments re-run from the cache with 0 model calls, identical verdict by verdict. | [Week 6](docs/results/WEEK6_RESULTS.md) |

**Read more:** [how everything works](docs/GUIDE.md), [week-by-week results](docs/results/README.md), and a [2-minute dashboard walkthrough](docs/DEMO.md).

## Results in detail

### Agreement with expert humans (MT-Bench test split, 1,251 cases)

| Judge | Accuracy, no ties | Cohen's kappa, no ties | Accuracy, with ties |
|---|---|---|---|
| Human vs human (ceiling) | 81.9% [78.2, 86.2] | 0.638 | 65.2% [60.7, 69.7] |
| **Qwen 3.5 9B, local via Ollama** | **80.2% [77.5, 83.3]** | **0.604** | **63.1% [59.1, 66.9]** |
| Baseline: prefer longer answer | 70.8% [67.4, 74.2] | 0.417 | 55.2% [51.1, 58.7] |
| Baseline: always pick A | 50.2% [47.9, 52.7] | 0.000 | 38.8% [36.3, 41.1] |
| Baseline: random | 48.0% [44.5, 51.6] | -0.040 | 33.0% [30.2, 35.9] |

The human ceiling matches the published MT-Bench figures (about 81% and 63%), which checks the data pipeline. Qwen's weak spots: it almost never says tie (3% of verdicts, against 23% of expert votes), it leans toward the answer shown first, and writing is its weakest category (71.7%).

**Hosted judges on larger samples** (each compared only with the experts on its own cases):

| Judge | Cases | Accuracy, no ties | Accuracy, with ties | Experts vs experts on these cases |
|---|---:|---|---|---|
| Gemini 3.5 Flash-Lite (free tier) | 600 | **85.4% [82.0, 88.5]** | 71.7% [67.9, 75.7] | 82.0% / 67.1% |
| gpt-oss-120b on Groq (free plan) | 320 | 84.6% [79.7, 89.3] | 69.4% [64.0, 74.5] | 83.4% / 69.9% |

On Gemini's 600 cases, Gemini beats Qwen by 5.4 points [+2.5, +8.9] with ties, mostly because Qwen rarely says tie (+2.3 [−0.2, +5.1] on the votes where the expert picked a side).

### Bias

| Judge | Cases | Position flip rate | First-position preference | Verbosity effect | Own-family gap |
|---|---:|---|---|---|---|
| **Qwen 3.5 9B (local)** | 1,251 | **23.4% [19.8, 27.0]** | **+14.8% [+10.7, +18.7]** | **−11.3% [−14.2, −8.4]** | no family in data |
| Baseline: prefer longer | 1,251 | 0.0% | 0.0% | +21.6% [+19.0, +24.2] | n/a |
| Gemini 3.5 Flash-Lite | 50 | 2.0% [0.0, 6.5] | +0.0% | −6.0% [−14.0, 0.0] | no family in data |
| Qwen 3.5 9B (same 50) | 50 | 6.0% [0.0, 14.3] | +4.0% [0.0, +11.1] | −2.0% [−8.9, +4.7] | no family in data |
| gpt-oss-120b on Groq | 50 | 8.0% [1.8, 17.0] | +4.0% [−3.6, +11.9] | −2.0% [−11.1, +6.3] | +4.3% [−5.6, +16.7] (OpenAI) |

- **Position:** the probe judges every case again with the answers swapped. On the cases where Qwen's verdict flips it is at chance (55%); on the rest it agrees with the experts 86% of the time.
- **Verbosity:** the probe pads one answer with a restatement of its own sentences (1.7× longer, nothing new).
- **Self-preference:** only gpt-oss has a family in MT-Bench (GPT-4, GPT-3.5). Its gap isn't significant at n = 50.
- The 50-case sample is easy (experts agree with each other 98% of the time on it), so it understates bias for every judge.

### Judging modes and calibration

**Gold answers help on math, reasoning and coding** (agreement with expert votes, ties included):

| Judge | Pairs | Pairwise | Single answer (1–10) | With gold answer (1–10) | Expert ceiling |
|---|---:|---|---|---|---|
| **Qwen 3.5 9B (local)** | 464 | 55.4% [47.2, 62.5] | 53.9% [48.2, 59.9] | **68.5% [63.2, 72.9]** | 73.3% |
| gpt-oss-120b on Groq | 134 | | 59.3% [51.2, 67.7] | **71.0% [62.5, 78.3]** | 69.2% |
| Gemini 3.5 Flash-Lite | 134 | | 65.8% [60.5, 71.4] | 61.5% [54.9, 69.0] | 69.2% |

- For Qwen the gold answer is worth **+13.0 points [+4.9, +20.8]** over pairwise (paired, same votes). The hosted judges' 134 pairs come from 6 questions, too few to separate their modes.
- **Rubric scoring (HelpSteer2, 0–4):** Qwen's helpfulness scores correlate with human ratings at Spearman 0.361 [0.290, 0.428] on 792 responses. The length baseline reaches 0.14 on helpfulness, but 0.59 on verbosity.

**Calibration.** Every judge is overconfident. Qwen (full split) states 94.5% on average but matches 63.1% of expert votes: **ECE 0.314 [0.276, 0.357]**. Its confidence separates right from wrong verdicts only weakly (AUROC 0.627), and the order-swap check is as informative (0.630). The two combined reach **0.696**. On a 50-case sample, Gemini (ECE 0.128, AUROC 0.861) and Groq (0.157, 0.886) rank their own mistakes far better.

![Reliability diagram](reports/reliability_test_1251cases.svg)

### Judge panel and cost (320 shared cases)

| Judge or panel | Agreement with experts (ties included) | Expert-decided votes | List price per 1,000 judgments | p50 latency |
|---|---|---|---:|---:|
| **Gemini 3.5 Flash-Lite** | **73.0% [67.9, 77.4]** | 86.0% | $1.33 | 1.6–3 s |
| Qwen 3.5 9B (local) | 69.7% [64.3, 74.7] | 84.6% | $0 | 9 s |
| gpt-oss-120b on Groq | 69.4% [63.8, 74.5] | 83.8% | $0.26 | 0.8 s |
| Panel of all three (majority vote) | 72.0% [66.8, 76.6] | 86.4% | $1.59 | slowest member |

- **Panel − best single judge: −1.0 [−2.4, +0.2]** with ties, +0.4 [−1.1, +2.0] on expert-decided votes. Two-judge panels do worse, because every disagreement becomes a tie. The judges mostly fail on the same cases.
- **Panel − each weaker judge:** +2.6 [+0.3, +5.1] over Groq and +2.3 [+0.0, +5.0] over Qwen. So the panel is insurance against picking the wrong judge, which "best", chosen after the fact, hides.
- **Agreement says what to trust:** unanimous verdicts (74.7% of cases) match the experts 80.4% of the time, split ones 46.8%.
- **Cost:** recorded spend is **$0.00** for every run. At paid list prices, every hosted judgment in the project would have cost $1.26. List prices are used only for this comparison, never to allow a call.

![Agreement vs cost](reports/frontier_test.svg)

## Quickstart

```bash
git clone https://github.com/omptl28/arbiter.git && cd arbiter
python3 -m venv .venv
.venv/bin/pip install -e ".[dev,web]"
.venv/bin/arbiter data fetch        # download MT-Bench human judgments, build cases
.venv/bin/pytest                    # 234 tests, no network or API key needed
.venv/bin/arbiter run configs/baseline_longer.toml
.venv/bin/arbiter dashboard         # http://127.0.0.1:8000 (read-only; makes no model calls)
```

**See the results without running anything:** open `reports/dashboard.html` in a browser. It is the whole dashboard as one file.

**What a fresh clone doesn't include:** the result store and the judge-call cache (`store/`). The live dashboard starts empty and fills in as you run judges. `arbiter benchmark` and `./scripts/demo.sh` replay runs from that cache, so they work once you have made those runs yourself. After that, re-runs are identical and take seconds (Qwen entries need `./scripts/start_ollama.sh` first).

`docker compose up` serves the dashboard in a container (not tested yet).

Free judges:

```bash
cp .env.example .env                 # then fill in GROQ_API_KEY= and GEMINI_API_KEY=
.venv/bin/arbiter doctor             # checks keys, Ollama, and the free-only lock; makes no model calls
.venv/bin/arbiter run configs/groq_gptoss120b.toml --limit 50     # free: ~130 cases/day
.venv/bin/arbiter run configs/gemini_flash_lite.toml --limit 50   # free: 500 requests/day
# Local: install Ollama from https://ollama.com/download first
./scripts/start_ollama.sh
ollama pull qwen3.5:9b               # one-time download, several GB
.venv/bin/arbiter run configs/ollama_qwen35_9b.toml --limit 50
```

## Staying free

| Judge | Why it costs nothing |
|---|---|
| Groq (Free plan) | The Free plan has no payment method, so it can't be charged. Arbiter reads only `GROQ_API_KEY`, pins the address to `api.groq.com`, allows only gpt-oss models, and checks the rate-limit headers on **every** response: if they show paid-plan limits, it stops at once. A daily limit stops the run; resume later. |
| Gemini (AI Studio free tier) | Google only bills a project after you link a billing account and prepay. Without one, going over a limit returns an error, never a charge. Arbiter reads only `GEMINI_API_KEY` (never `GOOGLE_API_KEY`), never uses Vertex AI, and only allows models on Google's free-tier list. When the daily quota runs out, the run stops; resume it the next day. |
| Ollama | Runs on your machine. Arbiter only talks to `localhost` and refuses Ollama's cloud models. |

To keep it free: **never upgrade your Groq account or add a card there, and never click "Set up billing" in Google AI Studio** for the project your key belongs to.

Free quotas: **Groq gpt-oss-120b** 30 requests/minute, 1,000/day, 8,000 tokens/minute, 200,000 tokens/day, so about 130 cases a day (a full run takes ~10 days). **Gemini Flash-Lite** 15/minute, 500/day (~3 days). **Gemini Flash** 5/minute, 20/day (samples only). Gemini's numbers were measured by others in 2026-09, since Google no longer publishes them. Each provider has its own quota, so running them side by side doesn't slow either down. Ollama has no limit.

## Data

Arbiter is benchmarked on the **MT-Bench human judgments** dataset from LMSYS: 80 multi-turn questions answered by six models, from GPT-4 down to LLaMA-13B, with 3,355 pairwise votes from expert human judges.

- **Source:** [`lmsys/mt_bench_human_judgments`](https://huggingface.co/datasets/lmsys/mt_bench_human_judgments) on Hugging Face (`human` split)
- **License:** [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/)
- **Paper:** Lianmin Zheng, Wei-Lin Chiang, Ying Sheng, Siyuan Zhuang, Zhanghao Wu, Yonghao Zhuang, Zi Lin, Zhuohan Li, Dacheng Li, Eric P. Xing, Hao Zhang, Joseph E. Gonzalez, Ion Stoica. "Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena." *NeurIPS 2023 Datasets and Benchmarks Track.* [arXiv:2306.05685](https://arxiv.org/abs/2306.05685)

**Changes made by Arbiter** (`arbiter/data/mtbench.py`): votes are grouped into 1,814 comparisons (question, turn, model pair); each comparison gets a fixed, hash-based presentation order, and the votes are relabeled to match it; questions are split into dev (24) and test (56) sets, stratified by category. The original votes are unchanged. The dataset itself isn't stored in this repository; `arbiter data fetch` downloads it from the source above and checks its SHA-256 checksum.

**The score modes also use** (`arbiter/data/scoresets.py`, SHA-256 checked):
- **MT-Bench questions and GPT-4 reference answers** from [FastChat](https://github.com/lm-sys/FastChat) (`fastchat/llm_judge/data/mt_bench/`, Apache-2.0). The gold answer for questions 101–130 is the human-written reference in `question.jsonl` when both turns have one, else GPT-4's.
- **HelpSteer2** validation set from NVIDIA ([`nvidia/HelpSteer2`](https://huggingface.co/datasets/nvidia/HelpSteer2), CC-BY-4.0): 519 prompts with two responses each, rated 0–4 by people on helpfulness, correctness, coherence, complexity and verbosity. Zhilin Wang et al., "HelpSteer2: Open-source dataset for training top-performing reward models", [arXiv:2406.08673](https://arxiv.org/abs/2406.08673). Arbiter puts 20% of prompts in dev by hash.

```bibtex
@inproceedings{zheng2023judging,
  title     = {Judging {LLM}-as-a-Judge with {MT}-Bench and Chatbot Arena},
  author    = {Zheng, Lianmin and Chiang, Wei-Lin and Sheng, Ying and Zhuang, Siyuan and Wu, Zhanghao and
               Zhuang, Yonghao and Lin, Zi and Li, Zhuohan and Li, Dacheng and Xing, Eric P. and
               Zhang, Hao and Gonzalez, Joseph E. and Stoica, Ion},
  booktitle = {Advances in Neural Information Processing Systems (Datasets and Benchmarks Track)},
  year      = {2023},
  url       = {https://arxiv.org/abs/2306.05685}
}
```

## Commands

| Command | What it does |
|---|---|
| `arbiter data fetch` / `stats` | Download and build cases / print counts and the human ceiling |
| `arbiter run CONFIG [--limit N] [--split dev\|test]` | Run a benchmark; writes a report when complete |
| `arbiter run CONFIG --resume RUN_ID` | Finish an interrupted run |
| `arbiter runs` | List runs with cost |
| `arbiter report RUN_ID` | Agreement report to `reports/` (Markdown and JSON) |
| `arbiter compare RUN_A RUN_B` | Check two runs gave identical verdicts (reproducibility) |
| `arbiter leaderboard [--split test]` | Compare judges |
| `arbiter templates list\|lock` | Prompt templates and their locked hashes |
| `arbiter cache stats` | Judge-call cache size and stored cost |
| `arbiter doctor` | Check keys, Ollama and the free-only lock (no model calls) |
| `arbiter run CONFIG --probe position\|verbosity` | Bias probe: judge each case with the answers swapped, or with one answer padded |
| `arbiter bias [RUN_ID]` | Bias report for a base run (position flip rate, verbosity effect, self-preference gap), or a table across judges |
| `arbiter run CONFIG --groups N` / `--dataset NAME` | Sample whole questions (keeps pairs complete for score modes) / run a config on another dataset |
| `arbiter modes` | Pairwise vs single-answer vs reference-based grading on the same MT-Bench pairs and votes |
| `arbiter calibration [RUN_ID]` | ECE, overconfidence, Brier, AUROC and a reliability diagram (SVG) for a run, or a table across judges |
| `arbiter panel` | Judge panels (majority, confidence-weighted, both answer orders, mean of scores) vs the best single judge; cost accounting; cost-quality chart (SVG). No model calls |
| `arbiter dashboard [--export FILE]` | Local web dashboard (FastAPI, 127.0.0.1:8000, read-only), or the same page as one static HTML file |
| `arbiter benchmark [--only TEXT]` | Re-run every headline experiment with `--cache-only` and check each against its original run; rebuild the reports and the dashboard |
| `arbiter run CONFIG --cache-only` | Answer from the cache only: a call that isn't cached is an error, never a request |

## Layout

```
arbiter/
  data/mtbench.py         MT-Bench loader: grouping, order, dev/test split, sampling
  data/scoresets.py       score-mode data: MT-Bench answers, gold answers, HelpSteer2 ratings
  data/datasets.py        dataset registry (name -> mode, loader, fingerprint)
  templates/              versioned prompt templates + lock file
  parsing.py              strict parsers: pairwise verdict, per-criterion scores
  judges/                 adapter interface; Groq, Gemini, Ollama adapters; rate limiter;
                          LLM judge; baselines; fake
  cache.py                content-hash judge-call cache
  store.py                SQLite results store
  orchestrator.py         concurrent, resumable batch runner
  metrics/                agreement, cluster bootstrap, bias, score-mode, calibration and panel metrics
  report.py               reports and leaderboard
  probes.py               bias-probe transforms (swap, pad)
  bias_report.py          bias reports and bias table
  score_report.py         score-mode reports and the modes table
  calibration_report.py   calibration reports and table
  panel_report.py         judge panel vs best single judge, cost table, frontier
  costs.py                tokens, list-price equivalent, latency and throughput per judge
  pricing.py              token prices; list-price equivalents for the free judges (never charged)
  plots.py                reliability diagram and cost-quality frontier (SVG)
  dashboard/              snapshot of every report, Markdown -> HTML, the page, the FastAPI app
  benchmark.py            full benchmark: reproduce every headline experiment from the cache
  cli.py                  command-line interface
configs/                  committed run configs
scripts/                  Ollama start/stop, terminal demo, extra analyses
docs/                     guide, dashboard walkthrough, per-week results
tests/                    pytest suite
Dockerfile, docker-compose.yml   the dashboard in a container (127.0.0.1 only)
```

## License

Code: [MIT](LICENSE). The datasets keep their own licenses (MT-Bench human judgments and HelpSteer2 are CC-BY-4.0); they are downloaded by `arbiter data fetch`, not stored in this repository.
