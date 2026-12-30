"""Unit & integration tests for QuantLab v2 no-lookahead invariance, weight bounds & Kenneth French parser."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from source.quantlab2.engine import run_walkforward_backtest, solve_min_variance_weights


def test_weight_invariants_and_strict_no_lookahead() -> None:
    rng = np.random.default_rng(42)
    dates = pd.date_range("2015-01-01", periods=320, freq="B")
    assets = [f"S{i}" for i in range(6)]
    ind_df = pd.DataFrame(rng.normal(0.0004, 0.01, size=(320, 6)), index=dates, columns=assets)
    ff5_df = pd.DataFrame(rng.normal(0.0002, 0.008, size=(320, 6)), index=dates, columns=["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF"])

    w = solve_min_variance_weights(ind_df.iloc[:252].to_numpy(), shrinkage=True, max_weight=0.30)
    assert abs(float(np.sum(w)) - 1.0) < 1e-6
    assert float(np.min(w)) >= -1e-9 and float(np.max(w)) <= 0.300001

    res1 = run_walkforward_backtest(ind_df, ff5_df, start_date="2015-01-01", end_date="2016-06-30", val_split_end="2016-01-01", lookback_days=252)
    # Corrupt ALL returns strictly from second rebalance onward and assert FIRST rebalance weights are IDENTICAL!
    ind_corrupt = ind_df.copy()
    ind_corrupt.iloc[252:] = -0.25
    res2 = run_walkforward_backtest(ind_corrupt, ff5_df, start_date="2015-01-01", end_date="2016-06-30", val_split_end="2016-01-01", lookback_days=252)
    assert res1["weight_history"][0] == res2["weight_history"][0], "Lookahead leakage detected at t=252!"


def test_real_kf_benchmark_and_api() -> None:
    bench_p = Path("reports/benchmark.json")
    assert bench_p.exists()
    bench = json.loads(bench_p.read_text(encoding="utf-8"))
    assert bench["strategies"]["ledoit_wolf_min_var"]["heldout"]["days"] > 1500

    from source.quantlab2 import api as api_mod

    with TestClient(api_mod.app) as client:
        assert client.get("/api/health").status_code == 200
        st = client.post("/api/stress", json={"strategy": "ledoit_wolf_min_var", "mkt_shock_pct": -10.0})
        assert st.status_code == 200 and st.json()["label"] == "RESEARCH_FACTOR_SENSITIVITY_ONLY"
        csv_r = client.get("/api/export/weights-csv")
        assert csv_r.status_code == 200 and "HiTec" in csv_r.text
