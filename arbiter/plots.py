"""Reliability diagram as a standalone SVG (no plotting library needed).

Top panel: accuracy against stated confidence, one line per judge, with the
diagonal of perfect calibration. Points below the diagonal are overconfident.
Bottom panel: how many vote pairs fall in each bin (log scale), since most
judges put nearly everything in the top bin.

Colors are the first three categorical slots of the dataviz reference palette
(they stay distinguishable for colorblind readers in every pairing), with their
own dark-mode steps. Bins with fewer than 20 pairs are drawn hollow: their
accuracy is too noisy to read. Every point has a hover tooltip.
"""

from __future__ import annotations

import math
from html import escape

SERIES = [("#2a78d6", "#3987e5"), ("#eb6834", "#d95926"), ("#1baf7a", "#199e70")]
MIN_SOLID = 20

W, PAD_L, PAD_R = 680, 64, 150
TOP, PLOT_H, GAP, COUNT_H, BOTTOM = 56, 360, 78, 110, 52
H = TOP + PLOT_H + GAP + COUNT_H + BOTTOM
PLOT_W = W - PAD_L - PAD_R


def _x(c: float) -> float:
    return PAD_L + c * PLOT_W


def _y(a: float) -> float:
    return TOP + (1 - a) * PLOT_H


def _count_top(nmax: int) -> int:
    """The count axis runs from 1 to the next power of ten at or above the largest bin."""
    return 10 ** max(1, math.ceil(math.log10(max(1, nmax))))


def _yc(n: int, nmax: int) -> float:
    top = TOP + PLOT_H + GAP
    if n <= 0:
        return top + COUNT_H
    return top + COUNT_H * (1 - math.log10(n) / math.log10(_count_top(nmax)))


def reliability_svg(series: list[tuple[str, list[dict], str]], title: str, subtitle: str = "") -> str:
    """`series`: (label, bins from metrics.calibration.reliability_bins, a one-line summary) per judge, at most 3."""
    if not 1 <= len(series) <= len(SERIES):
        raise ValueError(f"1 to {len(SERIES)} judges per diagram (colors stay distinguishable up to 3)")
    css_vars_l = "".join(f"--s{i}:{c[0]};" for i, c in enumerate(SERIES))
    css_vars_d = "".join(f"--s{i}:{c[1]};" for i, c in enumerate(SERIES))
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
           f'role="img" aria-label="{escape(title)}" font-family="system-ui, -apple-system, Segoe UI, sans-serif">',
           "<style>",
           f"svg{{--surface:#fcfcfb;--ink:#0b0b0b;--ink2:#52514e;--muted:#8a8984;--grid:#e6e5e1;{css_vars_l}}}",
           f"@media (prefers-color-scheme: dark){{svg{{--surface:#1a1a19;--ink:#f0efec;--ink2:#c3c2b7;"
           f"--muted:#8f8e88;--grid:#33332f;{css_vars_d}}}}}",
           ".t{fill:var(--ink)} .t2{fill:var(--ink2)} .m{fill:var(--muted)} .g{stroke:var(--grid)}",
           "</style>",
           f'<rect width="{W}" height="{H}" fill="var(--surface)"/>',
           f'<text x="{PAD_L}" y="24" class="t" font-size="16" font-weight="600">{escape(title)}</text>']
    if subtitle:
        out.append(f'<text x="{PAD_L}" y="42" class="t2" font-size="12">{escape(subtitle)}</text>')

    # grid and axes (recessive)
    for k in range(11):
        v = k / 10
        out.append(f'<line x1="{_x(v):.1f}" y1="{TOP}" x2="{_x(v):.1f}" y2="{TOP + PLOT_H}" class="g" stroke-width="1"/>')
        out.append(f'<line x1="{PAD_L}" y1="{_y(v):.1f}" x2="{PAD_L + PLOT_W}" y2="{_y(v):.1f}" class="g" stroke-width="1"/>')
        if k % 2 == 0:
            out.append(f'<text x="{_x(v):.1f}" y="{TOP + PLOT_H + 16}" class="m" font-size="11" text-anchor="middle">{v:.1f}</text>')
            out.append(f'<text x="{PAD_L - 8}" y="{_y(v) + 4:.1f}" class="m" font-size="11" text-anchor="end">{v:.1f}</text>')
    out.append(f'<text x="{PAD_L + PLOT_W / 2}" y="{TOP + PLOT_H + 32}" class="t2" font-size="12" text-anchor="middle">'
               "Stated confidence (bin mean)</text>")
    out.append(f'<text transform="translate(18 {TOP + PLOT_H / 2}) rotate(-90)" class="t2" font-size="12" '
               'text-anchor="middle">Share of expert votes matched</text>')
    out.append(f'<line x1="{_x(0)}" y1="{_y(0)}" x2="{_x(1)}" y2="{_y(1)}" stroke="var(--muted)" stroke-width="1.5" '
               'stroke-dasharray="5 4"/>')
    out.append(f'<text x="{_x(0.62):.1f}" y="{_y(0.66):.1f}" class="m" font-size="11" '
               f'transform="rotate(-{math.degrees(math.atan(PLOT_H / PLOT_W)):.1f} {_x(0.62):.1f} {_y(0.66):.1f})">'
               "perfect calibration</text>")

    # count panel frame
    ctop = TOP + PLOT_H + GAP
    nmax = max((b["n"] for _, bins, _ in series for b in bins), default=1)
    for n in (1, 10, 100, 1000, 10000):
        if n <= _count_top(nmax):
            y = _yc(n, nmax)
            out.append(f'<line x1="{PAD_L}" y1="{y:.1f}" x2="{PAD_L + PLOT_W}" y2="{y:.1f}" class="g" stroke-width="1"/>')
            out.append(f'<text x="{PAD_L - 8}" y="{y + 4:.1f}" class="m" font-size="11" text-anchor="end">{n:,}</text>')
    out.append(f'<text x="{PAD_L}" y="{ctop - 8}" class="t2" font-size="12">Vote pairs per confidence bin (log scale)</text>')
    out.append(f'<line x1="{PAD_L}" y1="{ctop + COUNT_H}" x2="{PAD_L + PLOT_W}" y2="{ctop + COUNT_H}" stroke="var(--muted)" stroke-width="1"/>')
    for k in range(0, 11, 2):
        out.append(f'<text x="{_x(k / 10):.1f}" y="{ctop + COUNT_H + 16}" class="m" font-size="11" text-anchor="middle">{k / 10:.1f}</text>')

    bar_w = (PLOT_W / 10 - 6) / len(series)
    label_ys: list[float] = []
    for si, (label, bins, summary) in enumerate(series):
        col = f"var(--s{si})"
        pts = [(b["mean_confidence"], b["accuracy"], b) for b in bins if b["n"] > 0]
        solid_pts = [p for p in pts if p[2]["n"] >= MIN_SOLID]  # only readable bins are joined by a line
        if len(solid_pts) > 1:
            d = " ".join(f"{'M' if i == 0 else 'L'}{_x(c):.1f},{_y(a):.1f}" for i, (c, a, _) in enumerate(solid_pts))
            out.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="2" stroke-linejoin="round"/>')
        for c, a, b in pts:
            solid = b["n"] >= MIN_SOLID
            tip = (f"{label}: confidence {b['lo']:.1f}-{b['hi']:.1f}, {b['n']:,} vote pairs, "
                   f"mean confidence {c:.3f}, matched {100 * a:.1f}%" + ("" if solid else " (too few to read)"))
            out.append(f'<g><title>{escape(tip)}</title><circle cx="{_x(c):.1f}" cy="{_y(a):.1f}" r="9" fill="transparent"/>'
                       f'<circle cx="{_x(c):.1f}" cy="{_y(a):.1f}" r="5" fill="{col if solid else "var(--surface)"}" '
                       f'stroke="{col if not solid else "var(--surface)"}" stroke-width="2"/></g>')
        # count bars, grouped per bin, 4px rounded tops, 2px gaps
        for k, b in enumerate(bins):
            if b["n"] <= 0:
                continue
            x0 = _x(k / 10) + 3 + si * bar_w
            y0 = _yc(b["n"], nmax)
            y0 = min(y0, ctop + COUNT_H - 3)  # a bin with 1 pair still shows a sliver
            out.append(f'<g><title>{escape(f"{label}: {b["n"]:,} vote pairs with confidence {b["lo"]:.1f}-{b["hi"]:.1f}")}</title>'
                       f'<path d="M{x0 + 1:.1f},{ctop + COUNT_H} V{y0 + 2:.1f} q0,-2 2,-2 H{x0 + bar_w - 3:.1f} '
                       f'q2,0 2,2 V{ctop + COUNT_H} Z" fill="{col}"/></g>')
        # direct label at the series' last point, nudged apart
        if pts:
            ly = _y((solid_pts or pts)[-1][1])
            for prev in label_ys:
                if abs(ly - prev) < 64:
                    ly = prev + 64
            label_ys.append(ly)
            lx = PAD_L + PLOT_W + 12
            out.append(f'<rect x="{lx}" y="{ly - 9:.1f}" width="10" height="10" rx="2" fill="{col}"/>')
            out.append(f'<text x="{lx + 16}" y="{ly:.1f}" class="t" font-size="12">{escape(label)}</text>')
            for li, part in enumerate(summary.split(" | ")):  # one short line per part, so it fits the margin
                out.append(f'<text x="{lx + 16}" y="{ly + 14 * (li + 1):.1f}" class="t2" font-size="11">{escape(part)}</text>')
    out.append(f'<text x="{PAD_L}" y="{H - 12}" class="m" font-size="11">Below the diagonal = overconfident. '
               f"Hollow points: fewer than {MIN_SOLID} vote pairs in the bin.</text>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# Cost-quality frontier (Week 5): agreement vs list-price cost per 1,000 judgments.

FW, FH = 680, 440
F_L, F_R, F_T, F_B = 64, 170, 56, 70


def frontier_svg(points: list[tuple[str, float, dict, str]], title: str, subtitle: str = "") -> str:
    """`points`: (label, $ per 1k judgments, accuracy CI dict with point/lo/hi, kind). Singles and panels get one color each."""
    if not points:
        raise ValueError("no points")
    pw, ph = FW - F_L - F_R, FH - F_T - F_B
    xmax = max(p[1] for p in points) or 1.0
    xmax = _nice_ceiling(xmax * 1.1)
    lo = min(p[2]["lo"] for p in points)
    hi = max(p[2]["hi"] for p in points)
    ylo, yhi = math.floor(lo * 20) / 20, math.ceil(hi * 20) / 20
    if yhi - ylo < 0.1:
        yhi = ylo + 0.1

    def X(v: float) -> float:
        return F_L + v / xmax * pw

    def Y(v: float) -> float:
        return F_T + (1 - (v - ylo) / (yhi - ylo)) * ph

    css_l = "".join(f"--s{i}:{c[0]};" for i, c in enumerate(SERIES))
    css_d = "".join(f"--s{i}:{c[1]};" for i, c in enumerate(SERIES))
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {FW} {FH}" width="{FW}" height="{FH}" role="img" '
           f'aria-label="{escape(title)}" font-family="system-ui, -apple-system, Segoe UI, sans-serif">',
           "<style>",
           f"svg{{--surface:#fcfcfb;--ink:#0b0b0b;--ink2:#52514e;--muted:#8a8984;--grid:#e6e5e1;{css_l}}}",
           f"@media (prefers-color-scheme: dark){{svg{{--surface:#1a1a19;--ink:#f0efec;--ink2:#c3c2b7;"
           f"--muted:#8f8e88;--grid:#33332f;{css_d}}}}}",
           ".t{fill:var(--ink)} .t2{fill:var(--ink2)} .m{fill:var(--muted)} .g{stroke:var(--grid)}",
           "</style>",
           f'<rect width="{FW}" height="{FH}" fill="var(--surface)"/>',
           f'<text x="{F_L}" y="24" class="t" font-size="16" font-weight="600">{escape(title)}</text>']
    if subtitle:
        out.append(f'<text x="{F_L}" y="42" class="t2" font-size="12">{escape(subtitle)}</text>')
    for k in range(6):
        xv = xmax * k / 5
        out.append(f'<line x1="{X(xv):.1f}" y1="{F_T}" x2="{X(xv):.1f}" y2="{F_T + ph}" class="g" stroke-width="1"/>')
        out.append(f'<text x="{X(xv):.1f}" y="{F_T + ph + 16}" class="m" font-size="11" text-anchor="middle">${xv:.2f}</text>')
    steps = int(round((yhi - ylo) / 0.05))
    for k in range(steps + 1):
        yv = ylo + k * 0.05
        out.append(f'<line x1="{F_L}" y1="{Y(yv):.1f}" x2="{F_L + pw}" y2="{Y(yv):.1f}" class="g" stroke-width="1"/>')
        out.append(f'<text x="{F_L - 8}" y="{Y(yv) + 4:.1f}" class="m" font-size="11" text-anchor="end">{100 * yv:.0f}%</text>')
    out.append(f'<text x="{F_L + pw / 2}" y="{F_T + ph + 34}" class="t2" font-size="12" text-anchor="middle">'
               "List-price equivalent per 1,000 judgments (USD; nothing was charged)</text>")
    out.append(f'<text transform="translate(18 {F_T + ph / 2}) rotate(-90)" class="t2" font-size="12" '
               'text-anchor="middle">Share of expert votes matched</text>')
    kinds = {"single": (0, "Single judge"), "panel": (1, "Panel (majority vote)")}
    # direct labels on the right of each point, nudged apart vertically
    placed: list[tuple[float, float]] = []
    for label, usd, ci, kind in sorted(points, key=lambda p: -p[2]["point"]):
        si, _ = kinds["single" if kind == "single" else "panel"]
        col = f"var(--s{si})"
        cx, cy = X(usd), Y(ci["point"])
        tip = f"{label}: {100 * ci['point']:.1f}% [{100 * ci['lo']:.1f}, {100 * ci['hi']:.1f}], ${usd:.3f} per 1,000 judgments"
        out.append(f'<g><title>{escape(tip)}</title>'
                   f'<line x1="{cx:.1f}" y1="{Y(ci["lo"]):.1f}" x2="{cx:.1f}" y2="{Y(ci["hi"]):.1f}" stroke="{col}" stroke-width="2" stroke-opacity="0.45"/>'
                   f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="10" fill="transparent"/>'
                   f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="{col}" stroke="var(--surface)" stroke-width="2"/></g>')
        ly = cy + 4
        for px, py in placed:
            if abs(px - cx) < 150 and abs(py - ly) < 14:
                ly = py + 14
        placed.append((cx, ly))
        width = 6.2 * len(label)  # rough width of 11px text
        # put the label on the left when another point (or its CI bar) sits in its way on the right
        blocked = any(cx < X(u) <= cx + 14 + width and Y(c["hi"]) - 8 <= ly <= Y(c["lo"]) + 8
                      for _, u, c, _ in points if (X(u), Y(c["point"])) != (cx, cy))
        if blocked and cx - 14 - width > F_L:
            out.append(f'<text x="{cx - 10:.1f}" y="{ly:.1f}" class="t" font-size="11" text-anchor="end">{escape(label)}</text>')
        else:
            out.append(f'<text x="{cx + 10:.1f}" y="{ly:.1f}" class="t" font-size="11">{escape(label)}</text>')
    # legend
    lx = F_L + pw + 24
    for i, (_, (si, name)) in enumerate(kinds.items()):
        y = F_T + 8 + i * 20
        out.append(f'<circle cx="{lx}" cy="{y}" r="5" fill="var(--s{si})"/>')
        out.append(f'<text x="{lx + 12}" y="{y + 4}" class="t2" font-size="12">{name}</text>')
    out.append(f'<text x="{F_L}" y="{FH - 12}" class="m" font-size="11">Bars: 95% cluster-bootstrap CI. '
               "Up and to the left is better.</text>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


def _nice_ceiling(v: float) -> float:
    if v <= 0:
        return 1.0
    exp = 10 ** math.floor(math.log10(v))
    for m in (1, 2, 2.5, 5, 10):
        if v <= m * exp:
            return m * exp
    return 10 * exp
