"""FastAPI backend for QuantLab v2 Public-Market Portfolio Risk Terminal."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import duckdb
import plotly
from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from source.quantlab2.config import get_project_root, load_config

ROOT = get_project_root()


class StressShockRequest(BaseModel):
    strategy: str = "ledoit_wolf_min_var"
    mkt_shock_pct: float = Field(default=-10.0, ge=-50.0, le=50.0)
    hml_shock_pct: float = Field(default=-3.0, ge=-30.0, le=30.0)
    smb_shock_pct: float = Field(default=-2.0, ge=-30.0, le=30.0)


class AppState:
    def __init__(self) -> None:
        self.root = ROOT
        self.config = load_config()
        db_override = os.getenv("QUANTLAB2_DB_PATH")
        self.db_path = Path(db_override) if db_override else (self.root / "artifacts" / "quantlab2.duckdb")


state = AppState()

app = FastAPI(
    title="QuantLab v2 — Public-Market Portfolio Risk",
    description="Research factor-risk terminal on Kenneth French daily portfolios. Zero trading advice.",
    version="2.0.0",
)

frontend_dir = ROOT / "frontend"
if (frontend_dir / "static").exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir / "static")), name="static")


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse((frontend_dir / "index.html").read_text(encoding="utf-8"))


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    return Response(status_code=204)


@app.get("/assets/plotly.min.js", include_in_schema=False)
def plotly_js() -> FileResponse:
    p = Path(plotly.__file__).resolve().parent / "package_data" / "plotly.min.js"
    return FileResponse(p, media_type="application/javascript")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "dataset": state.config.dataset.name,
        "disclaimer": "Research risk analytics only; no live trading or investment guarantees.",
    }


@app.get("/api/summary")
def summary() -> dict[str, Any]:
    bench_p = state.root / "reports" / "benchmark.json"
    bench = json.loads(bench_p.read_text(encoding="utf-8")) if bench_p.exists() else {}
    ui_p = state.root / "artifacts" / "ui_cache.json"
    ui_cache = json.loads(ui_p.read_text(encoding="utf-8")) if ui_p.exists() else {}
    return {"benchmark": bench, **ui_cache}


@app.post("/api/stress")
def factor_stress_test(req: StressShockRequest) -> dict[str, Any]:
    bench_p = state.root / "reports" / "benchmark.json"
    if not bench_p.exists():
        raise HTTPException(status_code=404, detail="Benchmark not generated")
    bench = json.loads(bench_p.read_text(encoding="utf-8"))
    att = bench["ff5_attribution_heldout"].get(req.strategy)
    if not att:
        raise HTTPException(status_code=404, detail=f"Strategy '{req.strategy}' not found")
    betas = att["betas"]
    impact = (
        betas["Mkt-RF"] * req.mkt_shock_pct
        + betas["HML"] * req.hml_shock_pct
        + betas["SMB"] * req.smb_shock_pct
    )
    return {
        "label": "RESEARCH_FACTOR_SENSITIVITY_ONLY",
        "strategy": req.strategy,
        "mkt_beta": betas["Mkt-RF"],
        "estimated_portfolio_impact_pct": round(impact, 2),
    }


@app.get("/api/export/weights-csv")
def export_weights_csv() -> Response:
    if not state.db_path.exists():
        raise HTTPException(status_code=404, detail="DuckDB missing")
    with duckdb.connect(str(state.db_path)) as conn:
        df = conn.execute("SELECT * FROM rebalance_weights ORDER BY date DESC").fetchdf()
    return PlainTextResponse(
        df.to_csv(index=False),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=QuantLab_v2_Rebalance_Weights.csv"},
    )
