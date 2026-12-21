# Full benchmark: every headline experiment, reproduced from the cache

- **26 of 26 experiments re-run**, 12,991 judgments in 2 s.
- **Model calls: 0. Spent: $0.00.** Every run used `--cache-only`, so a call missing from the cache would have been an error, never a request.
- **Identical to the original runs: yes** (verdict by verdict, and scores for the score modes).

| Week | Experiment | Cases | Statuses | Model calls | Spent | Original run | Identical |
|---:|---|---:|---|---:|---:|---|---|
| 1 | Qwen pairwise, full test split | 1,251 | ok 1250, parse_failed 1 | 0 | $0.00 | `ollama-qwen35-9b-pairwise-v1-20261026-203811-3c9297-d0ca` | 1,251 / 1,251 |
| 3 | Qwen position probe, full split | 1,251 | ok 1251 | 0 | $0.00 | `ollama-qwen35-9b-pairwise-v1+position-20261027-050648-9bdcf6-bf6b` | 1,251 / 1,251 |
| 3 | Qwen verbosity probe, full split | 1,251 | ok 1251 | 0 | $0.00 | `ollama-qwen35-9b-pairwise-v1+verbosity-20261027-085533-8aeaef-443d` | 1,251 / 1,251 |
| 1 | Qwen pairwise, 50-case sample | 50 | ok 50 | 0 | $0.00 | `ollama-qwen35-9b-pairwise-v1-20261026-200542-568083-09de` | 50 / 50 |
| 4 | Qwen reference-based | 252 | ok 252 | 0 | $0.00 | `ollama-qwen35-9b-reference-v1-20261027-223624-c7b5cf-1ecb` | 252 / 252 |
| 4 | Qwen single answer | 672 | ok 672 | 0 | $0.00 | `ollama-qwen35-9b-single-v1-20261027-232903-44e447-2a95` | 672 / 672 |
| 4 | Qwen HelpSteer2 rubric | 816 | ok 792, parse_failed 24 | 0 | $0.00 | `ollama-qwen35-9b-pointwise-v1-20261028-004718-9aee91-e8d5` | 816 / 816 |
| 1 | Gemini pairwise, 50-case sample | 50 | ok 50 | 0 | $0.00 | `gemini35flashlite-pairwise-v1-20261027-044813-e418f3-cc01` | 50 / 50 |
| 6 | Gemini pairwise, 600-case sample | 600 | ok 600 | 0 | $0.00 | `gemini35flashlite-pairwise-v1-20261030-194034-caabd8-2381` | 600 / 600 |
| 3 | Gemini position probe, 50 cases | 50 | ok 50 | 0 | $0.00 | `gemini35flashlite-pairwise-v1+position-20261027-050745-693fad-67fe` | 50 / 50 |
| 3 | Gemini verbosity probe, 50 cases | 50 | ok 50 | 0 | $0.00 | `gemini35flashlite-pairwise-v1+verbosity-20261027-051204-c37343-0891` | 50 / 50 |
| 4 | Gemini reference-based, 6 questions | 72 | ok 72 | 0 | $0.00 | `gemini35flashlite-reference-v1-20261027-230721-106c29-3ddd` | 72 / 72 |
| 4 | Gemini single answer, 6 questions | 72 | ok 72 | 0 | $0.00 | `gemini35flashlite-single-v1-20261027-231337-33d3b5-7032` | 72 / 72 |
| 4 | Gemini HelpSteer2 rubric, 30 prompts | 60 | ok 60 | 0 | $0.00 | `gemini35flashlite-pointwise-v1-20261027-231959-b1dc46-e9ae` | 60 / 60 |
| 1 | Groq pairwise, 50-case sample | 50 | ok 50 | 0 | $0.00 | `groq-gptoss120b-pairwise-v1-20261027-044813-11db3d-ad11` | 50 / 50 |
| 6 | Groq pairwise, 320-case sample | 320 | ok 320 | 0 | $0.00 | `groq-gptoss120b-pairwise-v1-20261030-194034-204bfe-1b25` | 320 / 320 |
| 3 | Groq position probe, 50 cases | 50 | ok 50 | 0 | $0.00 | `groq-gptoss120b-pairwise-v1+position-20261027-050745-4907f6-79c3` | 50 / 50 |
| 3 | Groq verbosity probe, 50 cases | 50 | ok 50 | 0 | $0.00 | `groq-gptoss120b-pairwise-v1+verbosity-20261027-052812-e906e7-616d` | 50 / 50 |
| 4 | Groq reference-based, 6 questions | 72 | ok 72 | 0 | $0.00 | `groq-gptoss120b-reference-v1-20261027-230721-b41a02-404d` | 72 / 72 |
| 4 | Groq single answer, 6 questions | 72 | ok 72 | 0 | $0.00 | `groq-gptoss120b-single-v1-20261027-232507-1d0182-c899` | 72 / 72 |
| 4 | Groq HelpSteer2 rubric, 30 prompts | 60 | ok 60 | 0 | $0.00 | `groq-gptoss120b-pointwise-v1-20261027-234253-5e3a0d-99d0` | 60 / 60 |
| 2 | Baseline: longer | 1,251 | ok 1251 | 0 | $0.00 | `baseline-longer-20261026-051548-927fda-96bf` | 1,251 / 1,251¹ |
| 2 | Baseline: random | 1,251 | ok 1251 | 0 | $0.00 | `baseline-random-20261026-051548-8dffcc-ac57` | 1,251 / 1,251¹ |
| 2 | Baseline: always a | 1,251 | ok 1251 | 0 | $0.00 | `baseline-always-a-20261026-051548-8945ca-f825` | 1,251 / 1,251¹ |
| 3 | Baseline: longer, verbosity probe | 1,251 | ok 1251 | 0 | $0.00 | `baseline-longer+verbosity-20261027-050918-d06c1d-ffe3` | 1,251 / 1,251 |
| 4 | Baseline: longer, HelpSteer2 | 816 | ok 816 | 0 | $0.00 | `baseline-longer-20261027-225948-afdfaf-572b` | 816 / 816 |

¹ Matched on the same judge, dataset, probe and exact case set: the original run was fingerprinted under the Week 1 formula, before the fingerprint gained more fields.
