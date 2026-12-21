"""Judge panels (Week 5): combine several judges' verdicts, then test the panel against the best single judge.

Rules for pairwise verdicts:
- `majority`: the label most members gave; no strict majority -> tie. With two
  members that means "agree, or tie".
- `confidence`: each member's vote weighs its stated confidence; the label with
  the largest total wins (an exact draw -> tie).

A panel verdict's confidence is the share of members that gave the panel's label,
so a unanimous verdict has confidence 1.

Comparisons are paired: the panel and the single judge are scored on exactly the
same (case, expert vote) rows, and the cluster bootstrap resamples questions.
Two scorings, both on identical rows for every judge:
- `with_ties`: every expert vote; the verdict must equal it (tie = tie).
- `expert_decided`: expert votes that picked a side; a judge tie counts as a miss.
  (The Week 2 "no ties" setup also drops the judge's ties, so each judge would be
  scored on different rows; that can't be paired.)
"""

from __future__ import annotations

from collections import Counter

import numpy as np

from arbiter.metrics.bootstrap import cluster_bootstrap
from arbiter.metrics.calibration import auroc
from arbiter.types import PairwiseCase, Verdict

RULES = ("majority", "confidence")
SCORINGS = ("with_ties", "expert_decided")


def majority_label(labels: list[str]) -> str:
    counts = Counter(labels).most_common()
    if len(counts) > 1 and counts[0][1] == counts[1][1]:
        return "tie"
    return counts[0][0] if counts[0][1] * 2 > len(labels) else "tie"


def confidence_label(votes: list[tuple[str, float]]) -> str:
    total: dict[str, float] = {}
    for label, conf in votes:
        total[label] = total.get(label, 0.0) + (conf if conf is not None else 0.5)
    ranked = sorted(total.items(), key=lambda t: -t[1])
    if len(ranked) > 1 and abs(ranked[0][1] - ranked[1][1]) < 1e-12:
        return "tie"
    return ranked[0][0]


def panel_verdicts(members: dict[str, dict[str, Verdict]], case_ids: list[str], rule: str = "majority"
                   ) -> dict[str, Verdict]:
    """One verdict per case from every member's ok verdict. Members missing a case are skipped for it."""
    if rule not in RULES:
        raise ValueError(f"rule must be one of {RULES}")
    out = {}
    for cid in case_ids:
        votes = [(m[cid].verdict, m[cid].confidence) for m in members.values()
                 if cid in m and m[cid].status == "ok" and m[cid].verdict]
        if not votes:
            continue
        labels = [lab for lab, _ in votes]
        label = majority_label(labels) if rule == "majority" else confidence_label(votes)
        share = sum(lab == label for lab in labels) / len(labels)
        out[cid] = Verdict(case_id=cid, verdict=label, confidence=share,
                           rationale=f"{rule} of {len(votes)}: " + ", ".join(labels))
    return out


def two_order_verdicts(base: dict[str, Verdict], swapped_mapped: dict[str, Verdict]) -> dict[str, Verdict]:
    """A judge with itself in both answer orders (swapped verdicts already mapped back): agree -> label, else tie."""
    return panel_verdicts({"order 1": base, "order 2": swapped_mapped}, sorted(base.keys() & swapped_mapped.keys()))


def _rows(cases: dict[str, PairwiseCase], verdicts: dict[str, Verdict], ids: list[str], scoring: str):
    """(matched, question id) per expert vote, in a fixed order so two judges' rows line up."""
    hit, grp = [], []
    for cid in ids:
        c, v = cases[cid], verdicts[cid]
        for hv in c.human_votes:
            if scoring == "expert_decided" and hv.label == "tie":
                continue
            hit.append(float(v.verdict == hv.label))
            grp.append(c.question_id)
    return np.array(hit), np.array(grp)


def accuracy_ci(cases: dict[str, PairwiseCase], verdicts: dict[str, Verdict], ids: list[str], scoring: str,
                n_boot: int = 2000) -> dict:
    hit, grp = _rows(cases, verdicts, ids, scoring)
    out = cluster_bootstrap(grp, lambda i: float(hit[i].mean()) if len(i) else float("nan"), n_boot)
    out["n_votes"] = int(len(hit))
    return out


def paired_difference(cases: dict[str, PairwiseCase], a: dict[str, Verdict], b: dict[str, Verdict],
                      ids: list[str], scoring: str, n_boot: int = 2000) -> dict:
    """Accuracy of `a` minus accuracy of `b` on identical rows, with a cluster-bootstrap CI."""
    ha, ga = _rows(cases, a, ids, scoring)
    hb, gb = _rows(cases, b, ids, scoring)
    assert len(ha) == len(hb) and (ga == gb).all()
    d = ha - hb
    out = cluster_bootstrap(ga, lambda i: float(d[i].mean()) if len(i) else float("nan"), n_boot)
    out["n_votes"] = int(len(d))
    return out


def unanimity(cases: dict[str, PairwiseCase], panel: dict[str, Verdict], ids: list[str], n_boot: int = 2000) -> dict:
    """How often the members all agree, how accurate those verdicts are, and agreement share as a confidence signal."""
    unan = [cid for cid in ids if panel[cid].confidence == 1.0]
    split = [cid for cid in ids if panel[cid].confidence < 1.0]
    conf, hit = [], []
    for cid in ids:
        for hv in cases[cid].human_votes:
            conf.append(panel[cid].confidence)
            hit.append(float(panel[cid].verdict == hv.label))
    return {
        "share_unanimous": len(unan) / max(1, len(ids)),
        "n_unanimous": len(unan),
        "accuracy_unanimous": accuracy_ci(cases, panel, unan, "with_ties", n_boot) if unan else None,
        "accuracy_split": accuracy_ci(cases, panel, split, "with_ties", n_boot) if split else None,
        "auroc_agreement_share": auroc(np.array(conf), np.array(hit)) if conf else float("nan"),
    }
