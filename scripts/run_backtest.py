"""Run QuantLab v2 Kenneth French ingestion, walk-forward backtest, DuckDB save & benchmark."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from source.quantlab2.config import load_config
from source.quantlab2.engine import parse_kf_first_table, persist_to_duckdb, run_walkforward_backtest


def main() -> None:
    cfg = load_config(ROOT / "config" / "default.yaml")
    raw_dir = ROOT / "data" / "raw"
    ff5_df, ff5_audit = parse_kf_first_table(raw_dir / "F-F_Research_Data_5_Factors_2x3_daily.csv")
    ind_df, ind_audit = parse_kf_first_table(raw_dir / "10_Industry_Portfolios_Daily.csv")

    res = run_walkforward_backtest(
        ind_df=ind_df,
        ff5_df=ff5_df,
        start_date=cfg.backtest.start_date,
        end_date=cfg.backtest.end_date,
        val_split_end=cfg.backtest.val_split_end,
        lookback_days=cfg.backtest.lookback_days,
        rebalance_freq=cfg.backtest.rebalance_freq_days,
        tcost_bps=cfg.backtest.transaction_cost_bps,
        max_weight=cfg.backtest.max_weight_cap,
        var_conf=cfg.backtest.var_confidence,
    )

    persist_to_duckdb(
        ROOT / "artifacts" / "quantlab2.duckdb",
        res["joined_df"],
        res["wealth_df"],
        res["weight_history"],
    )

    # Cache compact chart data for UI (< 150 KB)
    ui_data = {
        "wealth_series": res["wealth_df"].iloc[::5].to_dict(orient="records"),
        "latest_weights": res["weight_history"][-1] if res["weight_history"] else {},
        "industries": list(ind_df.columns),
    }
    (ROOT / "artifacts" / "ui_cache.json").write_text(json.dumps(ui_data, indent=2), encoding="utf-8")

    rep_dir = ROOT / "reports"
    rep_dir.mkdir(parents=True, exist_ok=True)
    card = f"""# QuantLab v2 Data Card — Kenneth French Daily Returns

## Source, Terms & Data Audit
- **Source**: {cfg.dataset.name}
- **URL**: {cfg.dataset.url}
- **License / Terms**: `{cfg.dataset.license}` (completely separate repo from legacy `quantlab`)
- **FF5 Daily CSV (`{ff5_audit['file']}`)**: `{ff5_audit['parsed_rows']:,}` trading days (`{ff5_audit['start_date']} .. {ff5_audit['end_date']}`), SHA-256 `{ff5_audit['sha256'][:16]}...`, missing sentinels `{ff5_audit['missing_sentinel_cells']}`
- **10 Industry Portfolios (`{ind_audit['file']}`)**: Value-Weighted Daily table ONLY, `{ind_audit['parsed_rows']:,}` days (`{ind_audit['start_date']} .. {ind_audit['end_date']}`), SHA-256 `{ind_audit['sha256'][:16]}...`, missing sentinels `{ind_audit['missing_sentinel_cells']}`
- **Walk-Forward Scope**: Dates `2005-01-01` .. `{ff5_audit['end_date']}`, Validation (`2006–2016`), Untouched Held-Out Test (`{res['heldout_range']}`).
- **Research Disclaimer**: Return-only daily portfolio series cannot support real intraday execution or single-stock fills; **no promised profit or trading advice**.
"""
    (rep_dir / "data_card.md").write_text(card, encoding="utf-8")

    bench: dict[str, Any] = {
        "generated_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "ff5_audit": ff5_audit,
        "ind10_audit": ind_audit,
        "heldout_range": res["heldout_range"],
        "tcost_bps_one_way": cfg.backtest.transaction_cost_bps,
        "max_weight_cap": cfg.backtest.max_weight_cap,
        "strategies": res["split_metrics"],
        "ff5_attribution_heldout": res["attribution"],
        "crisis_stress_observed": res["crisis_replay"],
        "limitations": [
            "Kenneth French 10-Industry portfolios are broad daily capitalization-weighted indices without real order-book depth or next-open execution fills.",
            "Ledoit-Wolf covariance and sample minimum-variance weights rely strictly on 252-day trailing returns (< t) and exclude transaction market-impact beyond flat 10 bps turnover fees.",
            "Research portfolio risk terminal only; no real brokerage orders or return guarantees.",
        ],
    }
    (rep_dir / "benchmark.json").write_text(json.dumps(bench, indent=2), encoding="utf-8")

    rows_md = "\n".join(
        f"| `{s}` | `{d['heldout']['ann_return_pct']}%` | `{d['heldout']['ann_vol_pct']}%` | `{d['heldout']['sharpe_net']}` | `{d['heldout']['max_drawdown_pct']}%` | `{d['annualized_turnover_pct']}%` | `{d['var_95_check']['heldout_exceedance_rate']:.2%}` | `{res['attribution'][s]['betas']['Mkt-RF']}` |"
        for s, d in res["split_metrics"].items()
    )
    md = f"""# QuantLab v2 Out-of-Sample Benchmark (`{res['heldout_range']}`)

- **Transaction Cost Assumption**: `{cfg.backtest.transaction_cost_bps}` bps one-way on monthly (21d) rebalances; **Strict zero-lookahead** (`returns <= t-1` only)
- **Max Weight Cap**: `{cfg.backtest.max_weight_cap:.0%}` long-only

| Strategy | Held-Out Ann Ret | Held-Out Ann Vol | Net Sharpe (vs RF) | Max Drawdown | Ann Turnover | 95% VaR Exceedance (Target 5%) | FF5 Mkt Beta |
|---|---:|---:|---:|---:|---:|---:|---:|
{rows_md}
"""
    (rep_dir / "benchmark.md").write_text(md, encoding="utf-8")
    lw = res["split_metrics"]["ledoit_wolf_min_var"]["heldout"]
    ew = res["split_metrics"]["equal_weight"]["heldout"]
    print(f"QuantLab v2 backtest complete -> EW Sharpe={ew['sharpe_net']} MDD={ew['max_drawdown_pct']}% | LedoitWolf Sharpe={lw['sharpe_net']} MDD={lw['max_drawdown_pct']}%")


if __name__ == "__main__":
    main()
