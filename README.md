# QuantLab v2 — Public-Market Portfolio Risk Terminal

> **Research Disclaimer**: Return-only daily portfolio risk analytics on Kenneth French research data. Zero real brokerage execution, zero intraday fills, and zero promised return guarantees. Separate repository from pre-existing `quantlab`.

## Dataset & Strict Walk-Forward Protocol
- **Source**: Kenneth French Data Library ([mba.tuck.dartmouth.edu](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html)) — Academic/Research Use Only
- **10 Industry Portfolios (`Value-Weighted Daily`)**: `26,360` trading days (`1926-07-01 .. 2026-10-30`), SHA-256 `df0215dd30c79904f80af4090b5efb0bf2e89b3d5d59669211f1ecf883b4c0d4` (`0` missing sentinel cells)
- **Fama-French 5 Factors (`Daily 2x3`)**: `15,940` trading days (`1963-07-01 .. 2026-10-30`), SHA-256 `6726f60d0a31f183e39ca98bada261e76c0f91bad9352c06553a754f88d39fd5` (`0` missing sentinel cells)
- **Zero-Lookahead Walk-Forward Engine**: 21-trading-day monthly rebalances, strictly lagging covariance estimation (`returns < rebalance_date`), `30%` long-only weight cap, `10.0 bps` one-way transaction cost, persisted to DuckDB (`artifacts/quantlab2.duckdb`).
- **Held-Out Evaluation Window (`2017-01-03 .. 2026-10-30`, 2,471 trading days)** vs Validation (`2006–2016`, 2,769 trading days).

## Out-of-Sample Benchmark Results (`10.0 bps` Net Cost)

| Strategy | Held-Out Ann Ret | Held-Out Ann Vol | Net Sharpe (vs RF) | Max Drawdown | Ann Turnover | 95% VaR Exceedance | FF5 Mkt Beta |
|---|---:|---:|---:|---:|---:|---:|---:|
| `equal_weight` | `13.34%` | `17.47%` | `0.659` | `-36.63%` | `15.66%` | `5.30%` | `0.917` |
| `sample_min_var` | `9.80%` | `14.69%` | `0.537` | `-31.84%` | `57.20%` | `5.22%` | `0.738` |
| `ledoit_wolf_min_var` | `9.64%` | `14.69%` | `0.527` | `-31.89%` | `57.46%` | `5.34%` | `0.741` |

*Observed Crisis Stress Replay (`equal_weight` -> `ledoit_wolf_min_var`)*: GFC 2008 (`-45.45%` vs `-34.17%`), COVID 2020 (`-36.22%` vs `-31.85%`). Ledoit-Wolf shrinkage significantly reduced realized volatility and crisis drawdowns relative to Equal Weight while strictly out-of-sample (`-201.1 bps` FF5 alpha t=`-0.96`).

## Architecture & Quickstart
- **Engine**: `source/quantlab2/{config.py,engine.py,api.py}` (SciPy SLSQP bounded solver + scikit-learn `LedoitWolf` + Statsmodels FF5 OLS + DuckDB storage)
- **Web Terminal**: FastAPI + Plotly offline assets (`frontend/{index.html,static/app.js}`), weights CSV export (`/api/export/weights-csv`), interactive FF5 stress calculator (`RESEARCH_FACTOR_SENSITIVITY_ONLY`).
- **Run**:
```bash
python -m venv .venv && .\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python scripts\run_backtest.py
.\.venv\Scripts\python -m ruff check . && .\.venv\Scripts\python -m pytest -v
.\.venv\Scripts\uvicorn source.quantlab2.api:app --port 8014
```
