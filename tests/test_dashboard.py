"""Week 6: the dashboard's Markdown converter, page, snapshot and FastAPI app."""

import math

import pytest

from arbiter.dashboard.md import inline, to_html
from arbiter.dashboard.page import render_page

SNAP = {
    "generated_at": "2026-10-30T12:00:00+00:00", "split": "test",
    "tiles": [{"label": "Agreement <b>", "value": 0.802, "fmt": "pct", "ci": {"point": 0.802, "lo": 0.775, "hi": 0.833},
               "note": "Qwen & co", "tab": "leaderboard"},
              {"label": "Gain", "value": 0.13, "fmt": "pts", "ci": {"point": 0.13, "lo": 0.049, "hi": 0.208},
               "note": "", "tab": "modes"},
              {"label": "ECE", "value": 0.314, "fmt": "num", "ci": {"point": 0.314, "lo": 0.276, "hi": 0.357},
               "note": "", "tab": "calibration"},
              {"label": "Money spent", "value": 0.0, "fmt": "usd", "ci": None, "note": "", "tab": "panel"}],
    "sections": [{"id": "leaderboard", "title": "Leaderboard", "intro": "x", "html": "<p>table</p>"}],
    "figures": {"frontier": "frontier_test.svg"},
    "runs": [{"run_id": "r1+position", "judge": "fake:j", "dataset": "mtbench_human", "split": "test", "status": "complete",
              "cases": 1251, "probe": "position", "template": "pairwise@v1", "created": "2026-10-26T20:38:11"}],
    "spend": {"recorded_usd": 0.0, "list_usd": 0.71},
}


# --- Markdown --------------------------------------------------------------------------------------
def test_markdown_tables_headings_lists():
    md = ("# Title\n\nSome **bold** and `code_x` text.\n\n| Judge | Cases |\n|---|---:|\n| `a` | 1,251 |\n\n"
          "- one\n  continued\n- two\n\n---\n")
    html = to_html(md, heading_offset=1)
    assert "<h2>Title</h2>" in html and "<strong>bold</strong>" in html and "<code>code_x</code>" in html
    assert '<th class="num">Cases</th>' in html and '<td class="num">1,251</td>' in html
    assert "<li>one continued</li><li>two</li>" in html and "<hr>" in html


def test_markdown_escapes_and_blocks_unsafe_links():
    assert "&lt;script&gt;" in to_html("<script>alert(1)</script>")
    assert "<a " not in inline("[x](javascript:alert(1))")
    assert 'href="https://example.org"' in inline("[x](https://example.org)")
    assert inline("`**not bold**`") == "<code>**not bold**</code>"
    assert inline("a * b * c") == "a * b * c"  # bare asterisks are not italics


# --- page -------------------------------------------------------------------------------------------
def test_page_renders_tiles_runs_and_escapes():
    svg = '<svg xmlns="http://www.w3.org/2000/svg"><title>tip</title></svg>'
    page = render_page(SNAP, {"frontier_test.svg": svg}, live=True)
    assert page.startswith("<!doctype html>") and "<title>Arbiter Dashboard</title>" in page
    assert "80.2%" in page and "+13.0 pts" in page and "0.314" in page and "$0.00" in page
    assert "Agreement &lt;b&gt;" in page and "Qwen &amp; co" in page
    assert 'href="api/runs/r1+position"' in page and svg in page
    assert "prefers-color-scheme: dark" in page and 'name="viewport"' in page
    static = render_page(SNAP, {}, live=False)
    assert "api/runs/" not in static and "<figure" not in static


# --- FastAPI app --------------------------------------------------------------------------------------
@pytest.fixture
def client(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from arbiter.dashboard import app as app_mod

    reports = tmp_path / "reports"
    reports.mkdir()
    (reports / "frontier_test.svg").write_text("<svg/>")
    (tmp_path / "secret.txt").write_text("nope")
    calls = []

    def fake_snapshot(store, split, reports_dir, n_boot):
        calls.append(1)
        s = dict(SNAP)
        s["tiles"] = SNAP["tiles"] + [{"label": "nan", "value": math.nan, "fmt": "num", "ci": None, "note": "", "tab": "x"}]
        return s

    monkeypatch.setattr(app_mod, "build_snapshot", fake_snapshot)
    app = app_mod.create_app(str(tmp_path / "results.sqlite"), "test", str(reports), warm=True)
    assert calls == [1]  # warm start builds the snapshot once, before any request
    return TestClient(app), calls


def test_app_routes(client):
    c, calls = client
    assert c.get("/healthz").json() == {"ok": True}
    r = c.get("/")
    assert r.status_code == 200 and "Arbiter" in r.text and calls == [1]
    s = c.get("/api/summary").json()
    assert s["tiles"][-1]["value"] is None  # NaN becomes null, so the JSON stays valid
    assert c.get("/api/runs").json()[0]["run_id"] == "r1+position"
    assert c.get("/figures/frontier_test.svg").headers["content-type"].startswith("image/svg+xml")
    assert c.get("/api/runs/does-not-exist").status_code == 404
    assert c.post("/api/refresh").status_code == 200 and calls == [1, 1]


@pytest.mark.parametrize("name", ["..%2fsecret.txt", "secret.txt", "..%2F..%2F.env", "x.svg"])
def test_app_figures_refuse_anything_but_existing_svgs(client, name):
    c, _ = client
    assert c.get(f"/figures/{name}").status_code == 404


# --- snapshot end to end on a temporary store --------------------------------------------------------------
def test_snapshot_end_to_end(runtime, cases, tmp_path, monkeypatch):
    from arbiter.config import DatasetConfig, JudgeConfig, RunConfig
    from arbiter.dashboard.snapshot import build_snapshot
    from arbiter.data import mtbench, scoresets
    from arbiter.orchestrator import run_benchmark
    from arbiter.store import ResultStore

    for model in ("fake-a", "fake-b"):
        cfg = RunConfig(f"d-{model}", DatasetConfig(split="test"),
                        JudgeConfig(kind="llm", provider="fake", model=model, template="pairwise@v1"), runtime)
        run_benchmark(cfg, cases=[c for c in cases if c.split == "test"] or cases, dataset_hash="h", log=lambda m: None)
    monkeypatch.setattr(mtbench, "load_cases", lambda *a, **k: cases)
    monkeypatch.setattr(scoresets, "load_mtbench_single", lambda *a, **k: [])
    store = ResultStore(runtime.results_db)
    try:
        snap = build_snapshot(store, "test", tmp_path / "rep", n_boot=50)
    finally:
        store.close()
    labels = [t["label"] for t in snap["tiles"]]
    assert "Agreement with experts" in labels and labels[-1] == "Money spent"
    assert {s["id"] for s in snap["sections"]} >= {"leaderboard", "bias", "modes", "calibration", "panel"}
    assert len(snap["runs"]) == 2 and (tmp_path / "rep" / "leaderboard_test.md").exists()
    page = render_page(snap, {}, live=False)
    assert "Agreement with experts" in page
