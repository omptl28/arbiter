# Dashboard walkthrough

What each part of the dashboard shows, in about two minutes. The quickest way in is the static copy: open [`reports/dashboard.html`](../reports/dashboard.html) in a browser (download it first; GitHub shows only the source). `arbiter dashboard` serves the same page live from your own runs at http://127.0.0.1:8000.

| Tab | What to look at | What it shows |
|---|---|---|
| **Overview** | The headline tiles | Every number is measured against human expert labels, with a 95% confidence interval, using free judges only. |
| **Leaderboard** | Qwen against the ceiling and the length baseline | A 9-billion-parameter local model agrees with experts 80.2% of the time, against 81.9% for experts with each other. Picking the longer answer already gets 70.8%, so that is the bar, not 50%. |
| **Bias** | Flip rate and verbosity effect | Swapping the two answers changes the verdict 23% of the time, mostly toward the first answer. Padding an answer with filler costs it 11 points. |
| **Judging modes** | The reference-based column | A gold answer on math, reasoning and coding is worth 13 points. Scoring one answer at a time costs 5. |
| **Calibration** | The reliability diagram | The judge states 94.5% confidence but matches 63% of expert votes: ECE 0.31. |
| **Panel & cost** | The cost-quality chart | Three judges by majority vote don't beat the best single one: −1.0 point at 1.2 times the list price. When all three agree they match experts 80% of the time, and 47% when they split, so the split cases are the ones to send to a human. |
| **Runs** | The run list | Every experiment, with its run ID, case count and cost. |

## In the terminal

`./scripts/demo.sh --pause` steps through the same results in the terminal, then starts the dashboard. It reads the local result store and judge-call cache, which aren't part of the repository, so run the judges first (see [Running the free judges](GUIDE.md#9-running-the-free-judges)).

## Common questions

- **How is "free" enforced?** A free-only lock refuses paid adapters before anything is sent. Groq's rate-limit headers are checked on every response, and Arbiter stops if they look like a paid plan. Recorded spend is $0.00 across every run.
- **Why cluster-bootstrap intervals?** Votes on one question share its difficulty, so whole questions are resampled, not single votes.
- **What would improve it?** Running the hosted judges on the full test split, adding a second local judge from a different model family (panels need independent errors), and recalibrating confidence on the dev split.
