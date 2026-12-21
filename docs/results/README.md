# Weekly results

One results document per week of the six-week plan. Each one records what that week was supposed to deliver, what was built, the tasks performed, the measured results, problems and fixes, and how to reproduce it.

The write-ups mention files in `store/` (the result store, cache and logs) and `data/`. Those are created locally and aren't in the repository. Local-judge timings are from an Apple M4 laptop.

| Week | Goal | Document | State |
|---|---|---|---|
| 1 | Judge adapter interface, one hosted judge, pairwise mode, MT-Bench loader | [WEEK1_RESULTS.md](WEEK1_RESULTS.md) | Done |
| 2 | Human-agreement metrics (accuracy, kappa) and the cache | [WEEK2_RESULTS.md](WEEK2_RESULTS.md) | Done |
| 3 | Position, verbosity and self-preference probes | [WEEK3_RESULTS.md](WEEK3_RESULTS.md) | Done |
| 4 | Pointwise and reference-based modes, calibration (ECE, reliability) | [WEEK4_RESULTS.md](WEEK4_RESULTS.md) | Done |
| 5 | Judge panel, cost accounting, a second and a local judge | [WEEK5_RESULTS.md](WEEK5_RESULTS.md) | Done |
| 6 | Dashboard, full benchmark run, README, demo | [WEEK6_RESULTS.md](WEEK6_RESULTS.md) | Done |

## Template for each week

1. **Header:** plan goal, the plan's "done when" line, status in one sentence, dates.
2. **Deliverables:** table with deliverable, what was built, where, evidence, state.
3. **Tasks performed:** numbered, in order.
4. **Results:** real numbers only, test split, 95% cluster-bootstrap CIs, with baselines and the human ceiling alongside.
5. **Problems found and fixed.**
6. **Artifacts:** run IDs, reports, configs.
7. **Reproduce:** exact commands.
8. **Open items carried forward.**
