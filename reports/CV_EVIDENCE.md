# CV Evidence — QuantLab v2 (`quantlab-market-risk-terminal`)

- **Repository**: `https://github.com/Saketh1966/quantlab-market-risk-terminal`
- **Implementation Commit SHA**: `8d462c0397f3c46e8ba915b84508d097642cb42f`
- **Status**: `VERIFIED_REAL_DATA`
- **Dataset**: Kenneth French Data Library (`10_Industry_Portfolios_Daily.csv` SHA-256 `df0215dd30c79904f80af4090b5efb0bf2e89b3d5d59669211f1ecf883b4c0d4`, `26,360` rows; `F-F_Research_Data_5_Factors_2x3_daily.csv` SHA-256 `6726f60d0a31f183e39ca98bada261e76c0f91bad9352c06553a754f88d39fd5`, `15,940` rows)
- **Verification**:
  - `ruff check .`: 0 errors
  - `pytest -v`: 2/2 passed in 3.35s (`test_weight_invariants_and_strict_no_lookahead`, `test_real_kf_benchmark_and_api`)
  - `scripts/smoke_e2e.py`: `strategies=3, plotly_svgs=24, console_errors=0, page_errors=0`

## CV Bullets (<= 115 chars each)
1. `Built zero-lookahead 10-Industry walk-forward backtester (DuckDB+SciPy) across 26,360 daily Kenneth French rows.`
2. `Cut held-out volatility (17.47% to 14.69%) and GFC drawdown (-45.45% to -34.17%) via Ledoit-Wolf shrinkage.`
3. `Verified 95% VaR exceedances (5.22%-5.34%), FF5 OLS betas, weight CSV export, ruff, pytest (2/2), Playwright UI.`
