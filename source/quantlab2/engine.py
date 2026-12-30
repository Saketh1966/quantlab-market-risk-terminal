"""Kenneth French parser, DuckDB store, strict no-lookahead SLSQP walk-forward & FF5 OLS."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.optimize import minimize
from sklearn.covariance import LedoitWolf

DATE_LINE_RE = re.compile(r"^\s*(\d{8}),(.*)$")


def parse_kf_first_table(csv_path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Parse first daily table from a Kenneth French CSV, stopping cleanly before equal-weight/footer."""
    lines = csv_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    header: list[str] | None = None
    rows: list[list[str]] = []
    started = False

    for idx, line in enumerate(lines):
        if not started:
            # Look for the comma-header immediately preceding YYYYMMDD data lines
            if "," in line and idx + 1 < len(lines) and DATE_LINE_RE.match(lines[idx + 1]):
                cols = [c.strip() for c in line.split(",")]
                cols[0] = "date_str"
                header = cols
                started = True
        else:
            m = DATE_LINE_RE.match(line)
            if not m:
                break
            vals = [x.strip() for x in line.split(",")]
            if header and len(vals) == len(header):
                rows.append(vals)

    if not header or not rows:
        raise ValueError(f"Failed locating Kenneth French daily table in {csv_path}")

    df = pd.DataFrame(rows, columns=header)
    df["date"] = pd.to_datetime(df["date_str"], format="%Y%m%d")
    num_cols = [c for c in header if c != "date_str"]
    missing_sentinel_cells = 0
    for c in num_cols:
        arr = pd.to_numeric(df[c], errors="coerce")
        miss_mask = arr <= -99.0
        missing_sentinel_cells += int(miss_mask.sum()) + int(arr.isna().sum())
        df[c] = np.where(miss_mask, np.nan, arr / 100.0)

    df = df.drop(columns=["date_str"]).sort_values("date").drop_duplicates(subset=["date"]).set_index("date")
    nan_rows = int(df.isna().any(axis=1).sum())
    df = df.dropna()
    return df, {
        "file": csv_path.name,
        "sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
        "parsed_rows": len(df),
        "missing_sentinel_cells": missing_sentinel_cells,
        "nan_rows_dropped": nan_rows,
        "start_date": df.index.min().strftime("%Y-%m-%d"),
        "end_date": df.index.max().strftime("%Y-%m-%d"),
    }


def solve_min_variance_weights(
    window_returns: np.ndarray,
    shrinkage: bool = True,
    max_weight: float = 0.30,
) -> np.ndarray:
    """Solve long-only minimum variance portfolio strictly from historical window returns."""
    n_assets = window_returns.shape[1]
    if shrinkage:
        cov = LedoitWolf(assume_centered=False).fit(window_returns).covariance_
    else:
        cov = np.cov(window_returns, rowvar=False) + np.eye(n_assets) * 1e-8

    w0 = np.full(n_assets, 1.0 / n_assets)
    bounds = tuple((0.0, max_weight) for _ in range(n_assets))
    constraints = ({"type": "eq", "fun": lambda w: float(np.sum(w) - 1.0)},)

    res = minimize(
        lambda w: float(w @ cov @ w),
        x0=w0,
        method="SLSQP",
        bounds=bounds,
        constraints=constraints,
        options={"ftol": 1e-9, "maxiter": 200},
    )
    if not res.success:
        return w0
    w = np.clip(res.x, 0.0, max_weight)
    return w / np.sum(w)


def run_walkforward_backtest(
    ind_df: pd.DataFrame,
    ff5_df: pd.DataFrame,
    start_date: str = "2005-01-01",
    end_date: str = "2026-12-31",
    val_split_end: str = "2016-12-31",
    lookback_days: int = 252,
    rebalance_freq: int = 21,
    tcost_bps: float = 10.0,
    max_weight: float = 0.30,
    var_conf: float = 0.95,
) -> dict[str, Any]:
    """Run strictly zero-lookahead walk-forward optimization on lagged return dates <= t-1."""
    joined = ind_df.join(ff5_df, how="inner")
    joined = joined.loc[(joined.index >= start_date) & (joined.index <= end_date)].copy()
    asset_cols = list(ind_df.columns)
    factor_cols = ["Mkt-RF", "SMB", "HML", "RMW", "CMA"]

    ret_mat = joined[asset_cols].to_numpy(dtype=np.float64)
    rf_arr = joined["RF"].to_numpy(dtype=np.float64)
    dates = joined.index
    n_days, n_assets = ret_mat.shape

    strategies = {
        "equal_weight": {"type": "ew"},
        "sample_min_var": {"type": "min_var", "shrinkage": False},
        "ledoit_wolf_min_var": {"type": "min_var", "shrinkage": True},
    }

    nav_series: dict[str, np.ndarray] = {}
    daily_rets: dict[str, np.ndarray] = {}
    var_exceedances: dict[str, dict[str, float]] = {}
    turnovers: dict[str, float] = {}
    weight_history: list[dict[str, Any]] = []

    eval_indices = range(lookback_days, n_days)

    for sname, cfg in strategies.items():
        w_cur = np.full(n_assets, 1.0 / n_assets)
        port_r = np.zeros(n_days, dtype=np.float64)
        port_var95 = np.full(n_days, np.nan)
        cum_turnover = 0.0
        rebal_events = 0

        for idx, t in enumerate(eval_indices):
            if idx % rebalance_freq == 0:
                # Strict no-lookahead: use returns STRICTLY from [t - lookback_days : t] (excludes day t!)
                hist_win = ret_mat[t - lookback_days : t]
                if cfg["type"] == "ew":
                    w_target = np.full(n_assets, 1.0 / n_assets)
                else:
                    w_target = solve_min_variance_weights(
                        hist_win, shrinkage=bool(cfg["shrinkage"]), max_weight=max_weight
                    )

                one_way_to = 0.5 * float(np.sum(np.abs(w_target - w_cur)))
                cost = 2.0 * one_way_to * (tcost_bps / 10_000.0) if idx > 0 else 0.0
                cum_turnover += one_way_to
                rebal_events += 1
                w_cur = w_target.copy()

                if sname == "ledoit_wolf_min_var":
                    rec = {"date": dates[t].strftime("%Y-%m-%d"), "turnover": round(one_way_to, 4)}
                    for col, wv in zip(asset_cols, w_cur):
                        rec[col] = round(float(wv), 4)
                    weight_history.append(rec)
            else:
                cost = 0.0

            # Lagged historical VaR forecast strictly from [t - lookback_days : t] applied to day t
            hist_port = ret_mat[t - lookback_days : t] @ w_cur
            port_var95[t] = float(np.quantile(hist_port, 1.0 - var_conf))

            gross_r = float(ret_mat[t] @ w_cur)
            net_r = gross_r - cost
            port_r[t] = net_r

            # Drift weights cleanly after day t realized return (no lookahead!)
            grown = w_cur * (1.0 + ret_mat[t])
            if np.sum(grown) > 0:
                w_cur = grown / np.sum(grown)

        daily_rets[sname] = port_r
        # Measure held-out VaR exceedance cleanly on post-val held-out period (> val_split_end)
        ho_mask = (dates > pd.Timestamp(val_split_end)) & (~np.isnan(port_var95))
        exc = float(np.mean(port_r[ho_mask] < port_var95[ho_mask])) if ho_mask.any() else 0.0
        var_exceedances[sname] = {
            "expected_rate": round(1.0 - var_conf, 4),
            "heldout_exceedance_rate": round(exc, 4),
            "heldout_days": int(ho_mask.sum()),
        }
        years_tot = len(eval_indices) / 252.0
        turnovers[sname] = round((cum_turnover / max(years_tot, 0.1)) * 100.0, 2)
        nav_series[sname] = np.cumprod(1.0 + port_r)

    # Compute split metrics: Validation (up to val_split_end) vs Untouched Held-Out (> val_split_end)
    split_metrics: dict[str, dict[str, Any]] = {}
    attribution: dict[str, dict[str, Any]] = {}
    crisis_replay: dict[str, dict[str, Any]] = {}

    val_mask = (dates >= dates[lookback_days]) & (dates <= pd.Timestamp(val_split_end))
    ho_mask = dates > pd.Timestamp(val_split_end)

    def _stats(r: np.ndarray, rf: np.ndarray, mask: np.ndarray) -> dict[str, float]:
        rs = r[mask]
        rfs = rf[mask]
        n = len(rs)
        ann_ret = float(np.prod(1.0 + rs) ** (252.0 / max(n, 1)) - 1.0)
        ann_vol = float(np.std(rs, ddof=1) * np.sqrt(252.0))
        ex = rs - rfs
        sharpe = float((np.mean(ex) / max(np.std(ex, ddof=1), 1e-9)) * np.sqrt(252.0))
        wealth = np.cumprod(1.0 + rs)
        peak = np.maximum.accumulate(wealth)
        mdd = float(np.min((wealth - peak) / peak))
        return {
            "days": int(n),
            "ann_return_pct": round(ann_ret * 100.0, 2),
            "ann_vol_pct": round(ann_vol * 100.0, 2),
            "sharpe_net": round(sharpe, 3),
            "max_drawdown_pct": round(mdd * 100.0, 2),
        }

    for sname in strategies:
        r = daily_rets[sname]
        split_metrics[sname] = {
            "validation": _stats(r, rf_arr, val_mask),
            "heldout": _stats(r, rf_arr, ho_mask),
            "annualized_turnover_pct": turnovers[sname],
            "var_95_check": var_exceedances[sname],
        }

        # OLS FF5 factor attribution on heldout excess returns with Newey-West HAC SEs
        y_ex = (r[ho_mask] - rf_arr[ho_mask]) * 100.0
        x_fac = sm.add_constant(joined.loc[ho_mask, factor_cols] * 100.0)
        ols = sm.OLS(y_ex, x_fac).fit(cov_type="HAC", cov_kwds={"maxlags": 5})
        attribution[sname] = {
            "ann_alpha_bps": round(float(ols.params["const"]) * 252.0 * 100.0, 1),
            "alpha_tstat": round(float(ols.tvalues["const"]), 2),
            "r_squared": round(float(ols.rsquared), 4),
            "betas": {c: round(float(ols.params[c]), 3) for c in factor_cols},
        }

        # Historical Stress Windows (GFC 2008 & COVID Feb-Mar 2020)
        gfc_m = (dates >= pd.Timestamp("2008-09-01")) & (dates <= pd.Timestamp("2009-03-09"))
        cov_m = (dates >= pd.Timestamp("2020-02-19")) & (dates <= pd.Timestamp("2020-03-23"))
        crisis_replay[sname] = {
            "gfc_2008_cum_return_pct": round(float((np.prod(1.0 + r[gfc_m]) - 1.0) * 100.0), 2) if gfc_m.any() else None,
            "covid_2020_cum_return_pct": round(float((np.prod(1.0 + r[cov_m]) - 1.0) * 100.0), 2) if cov_m.any() else None,
        }

    # Build held-out wealth curve series for UI cleanly rebased to 100 on 2017-01-03
    ho_dates = dates[ho_mask]
    wealth_df = pd.DataFrame({"date": ho_dates.strftime("%Y-%m-%d")})
    for sname in strategies:
        r_ho = daily_rets[sname][ho_mask]
        w_ho = 100.0 * np.cumprod(1.0 + r_ho)
        peak = np.maximum.accumulate(w_ho)
        wealth_df[f"{sname}_wealth"] = np.round(w_ho, 2)
        wealth_df[f"{sname}_dd_pct"] = np.round(((w_ho - peak) / peak) * 100.0, 2)

    return {
        "joined_df": joined,
        "split_metrics": split_metrics,
        "attribution": attribution,
        "crisis_replay": crisis_replay,
        "weight_history": weight_history,
        "wealth_df": wealth_df,
        "heldout_range": f"{ho_dates.min().strftime('%Y-%m-%d')} .. {ho_dates.max().strftime('%Y-%m-%d')}",
    }


def persist_to_duckdb(
    db_path: Path,
    joined_df: pd.DataFrame,
    wealth_df: pd.DataFrame,
    weight_history: list[dict[str, Any]],
) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    j_reset = joined_df.reset_index()
    w_df = pd.DataFrame(weight_history)
    with duckdb.connect(str(db_path)) as conn:
        conn.register("j_df", j_reset)
        conn.execute("CREATE OR REPLACE TABLE market_returns AS SELECT * FROM j_df")
        conn.register("wl_df", wealth_df)
        conn.execute("CREATE OR REPLACE TABLE heldout_wealth AS SELECT * FROM wl_df")
        conn.register("wt_df", w_df)
        conn.execute("CREATE OR REPLACE TABLE rebalance_weights AS SELECT * FROM wt_df")
