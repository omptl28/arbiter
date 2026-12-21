"""Render the dashboard snapshot as one self-contained HTML page (inline CSS, JS and SVG charts).

The same page is served by the FastAPI app and written by `arbiter dashboard --export`.
Colors follow the system light/dark setting, like the SVG charts. Without JavaScript
every section is shown one after another; with it, the sections become tabs.
"""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

CSS = """
:root{--bg:#f6f6f4;--surface:#fcfcfb;--ink:#0b0b0b;--ink2:#52514e;--muted:#8a8984;--line:#e6e5e1;
--accent:#2a78d6;--accent-soft:#e7f0fb;--good:#1baf7a;--chip:#efeeea;color-scheme:light dark}
@media (prefers-color-scheme: dark){:root{--bg:#121211;--surface:#1a1a19;--ink:#f0efec;--ink2:#c3c2b7;
--muted:#8f8e88;--line:#33332f;--accent:#3987e5;--accent-soft:#1c2a3b;--good:#199e70;--chip:#262624}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
.ab-wrap{max-width:1180px;margin:0 auto;padding:24px 16px 64px}
header.ab-top{display:flex;flex-wrap:wrap;align-items:baseline;gap:8px 16px;margin-bottom:4px}
header.ab-top h1{font-size:24px;margin:0;letter-spacing:-.01em}
.ab-sub{color:var(--ink2);margin:0 0 20px;max-width:780px}
.ab-meta{color:var(--muted);font-size:13px}
nav.ab-tabs{display:flex;gap:4px;overflow-x:auto;border-bottom:1px solid var(--line);margin:0 0 20px;scrollbar-width:thin}
nav.ab-tabs a{padding:9px 14px;color:var(--ink2);text-decoration:none;border-bottom:2px solid transparent;white-space:nowrap;font-weight:500}
nav.ab-tabs a:hover{color:var(--ink)}
nav.ab-tabs a[aria-selected=true]{color:var(--ink);border-bottom-color:var(--accent)}
.js section.ab-sec{display:none}.js section.ab-sec.on{display:block}
section.ab-sec{margin-bottom:40px}
section.ab-sec>h2{font-size:20px;margin:0 0 4px}
.ab-intro{color:var(--ink2);margin:0 0 16px}
.ab-tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px;margin-bottom:24px}
a.ab-tile{display:block;background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:14px 16px;color:inherit;text-decoration:none}
a.ab-tile:hover{border-color:var(--accent)}
.ab-tile .lab{font-size:13px;color:var(--ink2);font-weight:500}
.ab-tile .val{font-size:30px;font-weight:650;letter-spacing:-.02em;margin:2px 0;font-variant-numeric:tabular-nums}
.ab-tile .ci{font-size:12px;color:var(--muted);font-variant-numeric:tabular-nums}
.ab-tile .note{font-size:13px;color:var(--ink2);margin-top:6px}
.ab-figs{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:16px}
figure.ab-fig{margin:0;background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:12px;overflow-x:auto}
figure.ab-fig svg{max-width:100%;height:auto;display:block}
figure.ab-fig figcaption{font-size:13px;color:var(--ink2);margin-top:6px}
.ab-card{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:4px 18px 12px}
.ab-card h2{font-size:17px;margin:20px 0 8px}.ab-card h3{font-size:15px;margin:18px 0 6px}.ab-card h4{font-size:14px;margin:14px 0 6px}
.ab-card p,.ab-card li{color:var(--ink2);max-width:900px}.ab-card strong{color:var(--ink)}
.ab-table{overflow-x:auto;margin:8px 0 14px}
table{border-collapse:collapse;font-size:13.5px;font-variant-numeric:tabular-nums;min-width:100%}
th,td{padding:7px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{color:var(--ink2);font-weight:600;background:var(--chip);position:sticky;top:0}
td.num,th.num{text-align:right;white-space:nowrap}
td.nw{white-space:nowrap}
tbody tr:hover td{background:var(--accent-soft)}
code{font:12.5px ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--chip);padding:1px 5px;border-radius:4px;word-break:break-all}
a{color:var(--accent)}
.ab-filter{display:flex;gap:8px;align-items:center;margin:0 0 10px;flex-wrap:wrap}
.ab-filter input{font:inherit;padding:7px 10px;border:1px solid var(--line);border-radius:8px;background:var(--surface);color:var(--ink);min-width:260px;flex:1;max-width:420px}
.ab-pill{display:inline-block;font-size:12px;padding:1px 8px;border-radius:10px;background:var(--chip);color:var(--ink2)}
.ab-pill.ok{color:var(--good)}
footer{color:var(--muted);font-size:13px;margin-top:32px}
"""

JS = """
document.documentElement.classList.add('js');
(function(){
  var tabs=[].slice.call(document.querySelectorAll('nav.ab-tabs a'));
  var secs=[].slice.call(document.querySelectorAll('section.ab-sec'));
  function show(id){
    if(!secs.some(function(s){return s.id===id})) id=secs[0].id;
    secs.forEach(function(s){s.classList.toggle('on',s.id===id)});
    tabs.forEach(function(t){t.setAttribute('aria-selected',t.getAttribute('href')==='#'+id)});
  }
  window.addEventListener('hashchange',function(){show(location.hash.slice(1))});
  show(location.hash.slice(1));
  var f=document.getElementById('run-filter');
  if(f){f.addEventListener('input',function(){
    var q=f.value.toLowerCase().trim().split(/\\s+/);
    var n=0;
    document.querySelectorAll('#runs-table tbody tr').forEach(function(tr){
      var t=tr.textContent.toLowerCase(); var ok=q.every(function(w){return t.indexOf(w)>=0});
      tr.style.display=ok?'':'none'; if(ok) n++;
    });
    document.getElementById('run-count').textContent=n;
  });}
})();
"""


def _fmt(t: dict) -> tuple[str, str]:
    v, ci, f = t["value"], t.get("ci"), t["fmt"]
    if v is None:
        return "n/a", ""
    if f == "pct":
        return f"{100 * v:.1f}%", f"95% CI {100 * ci['lo']:.1f}–{100 * ci['hi']:.1f}%" if ci else ""
    if f == "pts":
        return f"{100 * v:+.1f} pts", f"95% CI {100 * ci['lo']:+.1f} to {100 * ci['hi']:+.1f}" if ci else ""
    if f == "usd":
        return f"${v:.2f}", ""
    return f"{v:.3f}", f"95% CI {ci['lo']:.3f}–{ci['hi']:.3f}" if ci else ""


def _figure(svgs: dict[str, str], key: str, name: str | None, caption: str) -> str:
    if not name or name not in svgs:
        return ""
    return f'<figure class="ab-fig">{svgs[name]}<figcaption>{escape(caption)}</figcaption></figure>'


def render_page(snap: dict, svgs: dict[str, str], live: bool = False) -> str:
    tabs = [("overview", "Overview")] + [(s["id"], s["title"]) for s in snap["sections"]] + [("runs", "Runs"), ("about", "About")]
    nav = "".join(f'<a href="#{i}" aria-selected="false">{escape(t)}</a>' for i, t in tabs)

    tiles = []
    for t in snap["tiles"]:
        val, ci = _fmt(t)
        tiles.append(f'<a class="ab-tile" href="#{escape(t["tab"])}"><div class="lab">{escape(t["label"])}</div>'
                     f'<div class="val">{escape(val)}</div><div class="ci">{escape(ci)}</div>'
                     f'<div class="note">{escape(t["note"])}</div></a>')
    figs = snap["figures"]
    overview = (f'<section class="ab-sec" id="overview"><h2>Overview</h2>'
                f'<p class="ab-intro">Headline numbers on the MT-Bench {escape(snap["split"])} split. Each tile links to the '
                f'report it comes from. All intervals are 95% cluster-bootstrap CIs over questions.</p>'
                f'<div class="ab-tiles">{"".join(tiles)}</div><div class="ab-figs">'
                + _figure(svgs, "frontier", figs.get("frontier"), "Agreement against list-price cost. Hover a point for its numbers.")
                + _figure(svgs, "reliability", figs.get("reliability"), "Stated confidence against accuracy. Below the diagonal is overconfident.")
                + "</div></section>")

    sections = []
    for s in snap["sections"]:
        extra = ""
        if s["id"] == "calibration":
            extra = _figure(svgs, "reliability", figs.get("reliability"), "Reliability diagram")
        if s["id"] == "panel":
            extra = _figure(svgs, "frontier", figs.get("frontier"), "Cost-quality frontier")
        sections.append(f'<section class="ab-sec" id="{escape(s["id"])}"><h2>{escape(s["title"])}</h2>'
                        f'<p class="ab-intro">{escape(s["intro"])}</p>'
                        + (f'<div class="ab-figs" style="margin-bottom:16px">{extra}</div>' if extra else "")
                        + f'<div class="ab-card">{s["html"]}</div></section>')

    rows = []
    for r in snap["runs"]:
        rid = escape(r["run_id"])
        link = f'<a href="api/runs/{rid}">{rid}</a>' if live else rid
        pill = "ok" if r["status"] == "complete" else ""
        rows.append(f'<tr><td><code>{link}</code></td><td><code>{escape(r["judge"])}</code></td><td>{escape(r["dataset"])}</td>'
                    f'<td>{escape(r["split"])}</td><td>{escape(r["probe"])}</td><td class="num">{r["cases"]:,}</td>'
                    f'<td><span class="ab-pill {pill}">{escape(r["status"])}</span></td>'
                    f'<td class="nw">{escape(r["created"][:16].replace("T", " "))}</td></tr>')
    runs = (f'<section class="ab-sec" id="runs"><h2>Runs</h2><p class="ab-intro">Every benchmark run in the store, newest first. '
            + ("Click a run id for its full report as JSON." if live else "") + "</p>"
            f'<div class="ab-filter"><input id="run-filter" type="search" placeholder="Filter: e.g. groq complete test" '
            f'aria-label="Filter runs"><span class="ab-meta"><span id="run-count">{len(rows)}</span> runs</span></div>'
            '<div class="ab-card"><div class="ab-table"><table id="runs-table"><thead><tr><th>Run</th><th>Judge</th>'
            '<th>Dataset</th><th>Split</th><th>Probe</th><th class="num">Cases</th><th>Status</th><th>Started (UTC)</th>'
            f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div></div></section>')

    about = ('<section class="ab-sec" id="about"><h2>About</h2><div class="ab-card">'
             "<p><strong>Arbiter</strong> runs LLM judges over model outputs and measures how far they can be trusted: "
             "agreement with human labels, position, verbosity and self-preference bias, calibration, judging modes, and "
             "whether a panel of judges beats the best single one.</p>"
             "<ul><li><strong>Data:</strong> MT-Bench human judgments (LMSYS, CC-BY-4.0), FastChat MT-Bench questions and "
             "reference answers (Apache-2.0), HelpSteer2 (NVIDIA, CC-BY-4.0).</li>"
             "<li><strong>Judges:</strong> gpt-oss-120b on Groq's free plan, Gemini 3.5 Flash-Lite on Google's free tier, and "
             "Qwen 3.5 9B running locally through Ollama. A free-only lock refuses paid APIs, so recorded spend is $0.</li>"
             "<li><strong>Method:</strong> versioned, locked prompt templates; a strict parser with repair turns; a content-hash "
             "cache so a re-run is identical and free; dev/test split by question; 95% cluster-bootstrap CIs.</li>"
             "<li><strong>Read-only:</strong> this dashboard never calls a model. It reads the local result store.</li></ul>"
             f"<p class=\"ab-meta\">Snapshot built {escape(snap['generated_at'])}.</p></div></section>")

    data = json.dumps({"generated_at": snap["generated_at"], "tiles": snap["tiles"], "spend": snap["spend"]})
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>Arbiter Dashboard</title>"
        f"<style>{CSS}</style></head><body><div class=\"ab-wrap\">"
        '<header class="ab-top"><h1>Arbiter</h1><span class="ab-meta">LLM-as-judge evaluation · '
        f'snapshot {escape(snap["generated_at"][:16].replace("T", " "))} UTC</span></header>'
        '<p class="ab-sub">Can an LLM judge be trusted? Every number here is measured against human labels on real '
        "benchmark data, with confidence intervals, using free judges only.</p>"
        f'<nav class="ab-tabs" aria-label="Sections">{nav}</nav>'
        + overview + "".join(sections) + runs + about +
        f'<footer>Recorded spend ${snap["spend"]["recorded_usd"]:.2f}. Built by <code>arbiter dashboard</code>.</footer>'
        f'</div><script type="application/json" id="arbiter-data">{escape(data, quote=False)}</script>'
        f"<script>{JS}</script></body></html>\n"
    )


def load_svgs(snap: dict, reports_dir: str | Path) -> dict[str, str]:
    from arbiter.dashboard.snapshot import SVG_NAME

    out = {}
    for name in set(snap["figures"].values()):
        p = Path(reports_dir) / name
        if SVG_NAME.match(name) and p.is_file():
            out[name] = p.read_text()
    return out
