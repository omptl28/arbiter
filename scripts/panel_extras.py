"""Week 5 extra checks on the shared hosted sample (no model calls):
1. the 3-judge panel minus each single judge (paired, with ties and expert-decided);
2. selective judging: accuracy on the cases kept when you send the rest to a human, at the coverage of
   panel unanimity, using (a) panel unanimity, (b) each judge's own stated confidence, (c) Qwen's order-consistency.

Run: .venv/bin/python scripts/panel_extras.py
"""
import numpy as np
from arbiter.data import mtbench
from arbiter.metrics import panel as pm
from arbiter.panel_report import members_pairwise, short, swapped_mapped
from arbiter.store import ResultStore

store = ResultStore("store/results.sqlite")
pc = {c.case_id: c for c in mtbench.load_cases(split="test")}
members, _ = members_pairwise(store, "test", pc)
judges = sorted(members, key=short)
common = sorted(set.intersection(*(set(members[j]) for j in judges)))
panel = pm.panel_verdicts(members, common)
print(f"{len(common)} common cases")
for j in judges:
    for s in pm.SCORINGS:
        d = pm.paired_difference(pc, panel, members[j], common, s, 2000)
        print(f"panel - {short(j):6s} {s:15s} {100*d['point']:+.1f} [{100*d['lo']:+.1f}, {100*d['hi']:+.1f}]")

unan = [c for c in common if panel[c].confidence == 1.0]
k = len(unan)
print(f"\nkeep {k}/{len(common)} cases ({100*k/len(common):.1f}%), send the rest to a human:")
def show(name, ids, verdicts):
    a = pm.accuracy_ci(pc, verdicts, ids, "with_ties", 2000)
    e = pm.accuracy_ci(pc, verdicts, ids, "expert_decided", 2000)
    print(f"  {name:42s} with ties {100*a['point']:.1f} [{100*a['lo']:.1f}, {100*a['hi']:.1f}]  expert-decided {100*e['point']:.1f}")
show("panel, unanimous cases", unan, panel)
for j in judges:
    ranked = sorted(common, key=lambda c: (-(members[j][c].confidence or 0), c))  # ties in confidence broken by id
    show(f"{short(j)}, its {k} most confident", ranked[:k], members[j])
qwen = next(j for j in judges if j.startswith("ollama"))
sw = swapped_mapped(store, qwen, "test")
cons = [c for c in common if c in sw and sw[c].verdict == members[qwen][c].verdict]
show(f"Qwen, order-consistent ({len(cons)} cases)", cons, members[qwen])
