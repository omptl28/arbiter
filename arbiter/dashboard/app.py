"""FastAPI app for the dashboard. Read-only: it reads the result store and never calls a model.

    arbiter dashboard                  # http://127.0.0.1:8000
    GET  /                             the dashboard page
    GET  /api/summary                  headline numbers, sections and runs (JSON)
    GET  /api/runs                     every run (JSON)
    GET  /api/runs/{run_id}            one run's agreement or score report (JSON)
    GET  /figures/{name}.svg           a chart from reports/
    POST /api/refresh                  rebuild the snapshot from the store
    GET  /healthz                      liveness
"""

from __future__ import annotations

import math
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, Response

from arbiter.dashboard.page import load_svgs, render_page
from arbiter.dashboard.snapshot import SVG_NAME, build_snapshot
from arbiter.store import ResultStore


def _clean(x):
    """JSON can't carry NaN; send null instead."""
    if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
        return None
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    return x


def create_app(db: str, split: str = "test", reports_dir: str = "reports", n_boot: int = 1000,
               warm: bool = False) -> FastAPI:
    """`warm=True` builds the snapshot now, so the first page load is instant."""
    app = FastAPI(title="Arbiter", description="LLM-as-judge evaluation dashboard (read-only)", version="1.0")
    state: dict = {}
    lock = threading.Lock()

    def refresh() -> dict:
        with lock:
            store = ResultStore(db)
            try:
                snap = build_snapshot(store, split, reports_dir, n_boot)
            finally:
                store.close()
            state["snap"] = snap
            state["page"] = render_page(snap, load_svgs(snap, reports_dir), live=True)
            return snap

    def snap() -> dict:
        return state.get("snap") or refresh()

    if warm:
        refresh()

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        snap()
        return state["page"]

    @app.get("/healthz")
    def healthz() -> dict:
        return {"ok": True}

    @app.get("/api/summary")
    def summary() -> JSONResponse:
        s = snap()
        return JSONResponse(_clean({k: s[k] for k in ("generated_at", "split", "tiles", "figures", "spend", "sections")}))

    @app.get("/api/runs")
    def runs() -> JSONResponse:
        return JSONResponse(_clean(snap()["runs"]))

    @app.get("/api/runs/{run_id}")
    def run(run_id: str) -> JSONResponse:
        from arbiter.report import build_report
        from arbiter.score_report import build_score_report

        store = ResultStore(db)
        try:
            try:
                info = store.get_run(run_id)
            except KeyError:
                raise HTTPException(404, "no such run")
            if store.run_mode(run_id) == "pairwise":
                r = build_report(store, run_id, n_boot=n_boot)
            else:
                r = build_score_report(store, run_id, n_boot=n_boot)
            r["status"] = info["status"]
        finally:
            store.close()
        return JSONResponse(_clean(r))

    @app.get("/figures/{name}")
    def figure(name: str) -> Response:
        p = Path(reports_dir) / name
        if not SVG_NAME.match(name) or not p.is_file():
            raise HTTPException(404, "no such figure")
        return Response(p.read_text(), media_type="image/svg+xml")

    @app.post("/api/refresh")
    def do_refresh() -> dict:
        s = refresh()
        return {"generated_at": s["generated_at"], "runs": len(s["runs"])}

    return app
