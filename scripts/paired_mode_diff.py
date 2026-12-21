"""Paired with-ties accuracy differences between judging modes (same pairs, same votes), cluster bootstrap by question.

Run: .venv/bin/python scripts/paired_mode_diff.py   (reads store/results.sqlite; no model calls)
"""
import numpy as np
from arbiter.store import ResultStore
from arbiter.data import mtbench, scoresets
from arbiter.metrics.agreement import judge_human_pairs
from arbiter.metrics.bootstrap import cluster_bootstrap
from arbiter import score_report as sr

store = ResultStore("store/results.sqlite")
pc = {c.case_id: c for c in mtbench.load_cases(split="test")}
ref_q = {c.group_id for c in scoresets.load_mtbench_single("test", True)}
runs = sr._mode_runs(store, "test")
V = {j: {m: sr._merged(store, rs, pc) for m, rs in ms.items()} for j, ms in runs.items()}

def diff(judge, a, b, keep, label):
    va, vb = V[judge][a], V[judge][b]
    ids = sorted(c for c in va.keys() & vb.keys() if keep(pc[c]))
    sub = {c: pc[c] for c in ids}
    pa = judge_human_pairs(sub, [va[c] for c in ids]); pb = judge_human_pairs(sub, [vb[c] for c in ids])
    assert [(p.case_id, p.right) for p in pa] == [(p.case_id, p.right) for p in pb]
    ca = np.array([p.left == p.right for p in pa], float); cb = np.array([p.left == p.right for p in pb], float)
    g = np.array([p.group for p in pa])
    r = cluster_bootstrap(g, lambda i: ca[i].mean() - cb[i].mean(), 2000)
    print(f"{label:55s} {len(ids):5d} pairs  {100*r['point']:+.1f} [{100*r['lo']:+.1f}, {100*r['hi']:+.1f}]")

allq = lambda c: True; refq = lambda c: c.question_id in ref_q
Q, G, R = "ollama:qwen3.5:9b", "gemini:gemini-3.5-flash-lite", "groq:openai/gpt-oss-120b"
diff(Q, "single", "pairwise", allq, "Qwen single - pairwise (all test pairs)")
diff(Q, "reference", "pairwise", refq, "Qwen reference - pairwise (math/reasoning/coding)")
diff(Q, "reference", "single", refq, "Qwen reference - single (math/reasoning/coding)")
diff(Q, "single", "pairwise", refq, "Qwen single - pairwise (math/reasoning/coding)")
diff(G, "reference", "single", refq, "Gemini reference - single (134)")
diff(R, "reference", "single", refq, "Groq reference - single (134)")
