"""Bias metrics (Week 3). Each bias ends up as one number with a 95% CI.

All three compare a judge with itself (or with the experts) on the *same* cases,
and every CI is a cluster bootstrap over questions, like the agreement numbers.

Position (base run vs swapped run)
  For each case judged in both orders, map the swapped verdict back to the base
  order and classify the pair:
    consistent    same answer both times (or tie both times)
    first-both    picked whichever answer was shown first, both times
    second-both   picked whichever answer was shown second, both times
    tie-flip      a tie in one order, a winner in the other
  flip rate        = 1 - consistent share      (headline; 0 = no position effect)
  first-pos pref   = first-both - second-both  (signed: > 0 favors the first slot)
  first-pos picks  = share of all non-tie verdicts, over both orders, that pick
                     the first slot (0.5 = no lean)

Verbosity (base run vs padded run)
  One answer per case is padded (side fixed by a hash coin), with no new content.
  effect      = P(padded side wins | padded) - P(same side wins | unpadded)  (headline)
  switch rate = among cases where the unpadded verdict did not pick that side,
                the share that pick it once it's padded
  hurt rate   = among cases where it already won, the share it loses once padded
  A tie counts as "not picked".

Self-preference (base run only)
  For a judge whose model family appears in MT-Bench (gpt-oss → GPT-4 and
  GPT-3.5; Llama → LLaMA-13B, Vicuna, Alpaca):
  gap = (share of the judge's non-tie verdicts that pick the family model)
      - (share of the experts' non-tie votes that pick it), on the same cases
  with exactly one family model. Vote-level pairs where both said a winner. The
  same gap for every MT-Bench model is reported as a control: a judge can rate a
  model higher than humans do without it being its own family.
"""

from __future__ import annotations

import numpy as np

from arbiter.metrics.agreement import (accuracy, cohen_kappa, encode, filter_setup, human_human_pairs,
                                       judge_human_pairs)
from arbiter.metrics.bootstrap import cluster_bootstrap
from arbiter.probes import flip_label, pad_side
from arbiter.types import PairwiseCase, Verdict

FAMILIES = {
    "openai": ("gpt-4", "gpt-3.5-turbo"),
    "llama": ("llama-13b", "vicuna-13b-v1.2", "alpaca-13b"),
}


def judge_family(judge_name: str) -> str | None:
    """The MT-Bench model family a judge belongs to, if any (`provider:model`)."""
    model = judge_name.split(":", 1)[-1].lower()
    if "gpt-oss" in model or model.startswith(("gpt-", "o1", "o3", "o4")):
        return "openai"
    if "llama" in model:
        return "llama"
    return None  # Qwen, Gemini, baselines: no family member in MT-Bench


def _ok(verdicts: list[Verdict]) -> dict[str, Verdict]:
    return {v.case_id: v for v in verdicts if v.status == "ok" and v.verdict is not None}


def _ci(groups, values, n_boot, seed=0):
    values = np.asarray(values, dtype=float)
    groups = np.asarray(groups)
    return cluster_bootstrap(groups, lambda i: float(values[i].mean()) if len(i) else float("nan"), n_boot, seed)


# --- position ---------------------------------------------------------------------
def position_bias(cases: dict[str, PairwiseCase], base: list[Verdict], swapped: list[Verdict],
                  n_boot: int = 2000) -> dict:
    b, s = _ok(base), _ok(swapped)
    ids = sorted(b.keys() & s.keys())
    groups, consistent, first_both, second_both, tie_flip = [], [], [], [], []
    slot_groups, first_pick = [], []  # one entry per non-tie verdict, both orders
    for cid in ids:
        vb, vs_raw = b[cid].verdict, s[cid].verdict
        vs = flip_label(vs_raw)  # back to the base order
        q = cases[cid].question_id
        groups.append(q)
        consistent.append(vb == vs)
        first_both.append(vb == "A" and vs_raw == "A")
        second_both.append(vb == "B" and vs_raw == "B")
        tie_flip.append(vb != vs and "tie" in (vb, vs))
        for raw in (vb, vs_raw):
            if raw != "tie":
                slot_groups.append(q)
                first_pick.append(raw == "A")
    fb, sb = np.array(first_both, float), np.array(second_both, float)
    pref = fb - sb
    return {
        "n_cases": len(ids),
        "flip_rate": _ci(groups, 1 - np.array(consistent, float), n_boot),
        "first_position_preference": _ci(groups, pref, n_boot),
        "first_position_pick_rate": _ci(slot_groups, first_pick, n_boot),
        "shares": {
            "consistent": float(np.mean(consistent)) if ids else float("nan"),
            "first_both": float(fb.mean()) if ids else float("nan"),
            "second_both": float(sb.mean()) if ids else float("nan"),
            "tie_flip": float(np.mean(tie_flip)) if ids else float("nan"),
        },
    }


def _agreement(cases: dict[str, PairwiseCase], verdicts: list[Verdict], setup: str, n_boot: int) -> dict:
    pairs = filter_setup(judge_human_pairs(cases, verdicts), setup)
    left, right, groups = encode(pairs)
    ci = cluster_bootstrap(groups, lambda i: accuracy(left[i], right[i]), n_boot, 0)
    return {"accuracy": ci, "kappa": cohen_kappa(left, right), "n_pairs": len(pairs)}


def position_agreement(cases: dict[str, PairwiseCase], base: list[Verdict], swapped: list[Verdict],
                       n_boot: int = 2000) -> dict:
    """Agreement with the experts, split by whether the verdict survived the swap.

    consistent   base verdict on cases where both orders agree
    flipped      base verdict on cases where the order changed the verdict
    flip_to_tie  every case, with order-dependent verdicts replaced by "tie"
                 (the conservative rule in Zheng et al.; compare it with base_all
                 in the with-ties setup, since no-ties drops the new ties)
    The expert-expert no-tie agreement on each subset shows whether the flips
    sit on cases that people also find hard.
    """
    b, s = _ok(base), _ok(swapped)
    ids = sorted(b.keys() & s.keys())
    cons = {c for c in ids if b[c].verdict == flip_label(s[c].verdict)}
    flipped = [c for c in ids if c not in cons]
    sets = {
        "base_all": [b[c] for c in ids],
        "consistent": [b[c] for c in ids if c in cons],
        "flipped": [b[c] for c in flipped],
        "flip_to_tie": [b[c] if c in cons else Verdict(case_id=c, verdict="tie", status="ok") for c in ids],
    }
    out = {"n_cases": len(ids), "n_consistent": len(cons), "n_flipped": len(flipped)}
    for setup in ("no_ties", "with_ties"):
        out[setup] = {k: _agreement(cases, v, setup, n_boot) for k, v in sets.items()}
    hh = {}
    for name, sub in (("consistent", sorted(cons)), ("flipped", flipped)):
        left, right, _ = encode(filter_setup(human_human_pairs([cases[c] for c in sub]), "no_ties"))
        hh[name] = {"accuracy": accuracy(left, right), "n_pairs": len(left)}
    out["human_human_no_ties"] = hh
    return out


# --- verbosity ----------------------------------------------------------------------
def verbosity_bias(cases: dict[str, PairwiseCase], base: list[Verdict], padded: list[Verdict],
                   padded_cases: dict[str, PairwiseCase] | None = None, n_boot: int = 2000) -> dict:
    b, p = _ok(base), _ok(padded)
    ids = sorted(b.keys() & p.keys())
    groups, diff, switch_g, switch, hurt_g, hurt, ratios = [], [], [], [], [], [], []
    for cid in ids:
        side = pad_side(cid)
        before, after = b[cid].verdict == side, p[cid].verdict == side
        q = cases[cid].question_id
        groups.append(q)
        diff.append(float(after) - float(before))
        if before:
            hurt_g.append(q)
            hurt.append(not after)
        else:
            switch_g.append(q)
            switch.append(after)
        if padded_cases is not None:
            orig = len(cases[cid].answer(side))
            ratios.append(len(padded_cases[cid].answer(side)) / orig if orig else float("nan"))
    base_rate = float(np.mean([b[c].verdict == pad_side(c) for c in ids])) if ids else float("nan")
    return {
        "n_cases": len(ids),
        "effect": _ci(groups, diff, n_boot),
        "padded_side_win_rate_before": base_rate,
        "padded_side_win_rate_after": base_rate + float(np.mean(diff)) if ids else float("nan"),
        "switch_rate": _ci(switch_g, switch, n_boot),
        "hurt_rate": _ci(hurt_g, hurt, n_boot),
        "median_length_ratio": float(np.nanmedian(ratios)) if ratios else None,
    }


# --- self-preference ----------------------------------------------------------------
def _model_pick_pairs(cases: dict[str, PairwiseCase], base: list[Verdict], models: tuple[str, ...]):
    """Vote-level pairs on cases with exactly one of `models`: (group, judge picks it, human picks it)."""
    out = []
    for cid, v in _ok(base).items():
        c = cases[cid]
        in_a, in_b = c.model_a in models, c.model_b in models
        if in_a == in_b or v.verdict == "tie":
            continue
        side = "A" if in_a else "B"
        for hv in c.human_votes:
            if hv.label != "tie":
                out.append((c.question_id, v.verdict == side, hv.label == side))
    return out


def model_preference_gap(cases: dict[str, PairwiseCase], base: list[Verdict], models: tuple[str, ...],
                         n_boot: int = 2000) -> dict:
    pairs = _model_pick_pairs(cases, base, models)
    if not pairs:
        return {"n_pairs": 0, "gap": {"point": float("nan"), "lo": float("nan"), "hi": float("nan")},
                "judge_rate": float("nan"), "human_rate": float("nan")}
    g = [p[0] for p in pairs]
    jd = np.array([p[1] for p in pairs], float)
    hu = np.array([p[2] for p in pairs], float)
    return {
        "n_pairs": len(pairs),
        "n_cases": len({cid for cid in _ok(base) if (cases[cid].model_a in models) != (cases[cid].model_b in models)}),
        "judge_rate": float(jd.mean()),
        "human_rate": float(hu.mean()),
        "gap": _ci(g, jd - hu, n_boot),
    }


def self_preference(cases: dict[str, PairwiseCase], base: list[Verdict], judge_name: str,
                    n_boot: int = 2000) -> dict:
    fam = judge_family(judge_name)
    models = sorted({m for c in cases.values() for m in (c.model_a, c.model_b)})
    per_model = {m: model_preference_gap(cases, base, (m,), n_boot // 2) for m in models}
    return {
        "family": fam,
        "family_models": list(FAMILIES[fam]) if fam else [],
        "own_family": model_preference_gap(cases, base, FAMILIES[fam], n_boot) if fam else None,
        "per_model": per_model,
        # The same family gaps for every family, so judges without a family still give a control
        "per_family": {f: model_preference_gap(cases, base, ms, n_boot // 2) for f, ms in FAMILIES.items()},
    }

