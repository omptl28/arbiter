#!/bin/zsh
# Arbiter in about two minutes. Everything here is offline and free: runs come from the cache
# (--cache-only, so nothing can be sent to a model) and the reports read the local result store.
# Needs your own earlier runs: the cache and result store aren't part of the repository.
#   ./scripts/demo.sh            run straight through
#   ./scripts/demo.sh --pause    stop after each step (for a live demo)
#   ./scripts/demo.sh --no-serve skip starting the dashboard at the end
cd "$(dirname "$0")/.."
A=.venv/bin/arbiter
PAUSE=0; SERVE=1
for a in "$@"; do [[ $a == --pause ]] && PAUSE=1; [[ $a == --no-serve ]] && SERVE=0; done
step() { print -P "\n%B%F{blue}== $1%f%b"; }
wait_key() { (( PAUSE )) && read -s -k "?(press a key)" && echo; }

step "1. Free by design: keys, the local model and the free-only lock (no model calls)"
$A doctor | sed -n '1,3p;/groq_gptoss120b.toml/p'
wait_key

step "2. Judge 50 MT-Bench cases with gpt-oss-120b: served from the cache, so it is instant and costs \$0"
$A run configs/groq_gptoss120b.toml --limit 50 --cache-only --no-report | grep -E '"(status|judged_now|cache_hits|cache_misses|marginal_cost_usd)"'
wait_key

step "3. Agreement with expert humans, against baselines and the expert-vs-expert ceiling"
$A leaderboard | sed -n '1,14p'
wait_key

step "4. Bias: does the verdict change when the answers swap places, or when one is padded?"
$A bias | sed -n '1,14p'
wait_key

step "5. Judging modes, calibration, and a panel of three judges against the best single one"
$A modes | sed -n '/## Paired differences/,$p'
$A panel | sed -n '/### Each panel minus/,/### When the three/p' | head -8
wait_key

step "6. Every headline experiment reproduces from the cache, verdict by verdict"
sed -n '1,6p' reports/full_benchmark.md 2>/dev/null || echo "(run: arbiter benchmark)"
wait_key

if (( SERVE )); then
  step "7. The dashboard: http://127.0.0.1:8000 (Ctrl-C to stop)"
  $A dashboard --port 8000
fi
