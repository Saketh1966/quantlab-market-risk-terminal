# QuantLab v2 Out-of-Sample Benchmark (`2017-01-03 .. 2026-10-30`)

- **Transaction Cost Assumption**: `10.0` bps one-way on monthly (21d) rebalances; **Strict zero-lookahead** (`returns <= t-1` only)
- **Max Weight Cap**: `30%` long-only

| Strategy | Held-Out Ann Ret | Held-Out Ann Vol | Net Sharpe (vs RF) | Max Drawdown | Ann Turnover | 95% VaR Exceedance (Target 5%) | FF5 Mkt Beta |
|---|---:|---:|---:|---:|---:|---:|---:|
| `equal_weight` | `13.34%` | `17.47%` | `0.659` | `-36.63%` | `15.66%` | `5.30%` | `0.917` |
| `sample_min_var` | `9.8%` | `14.69%` | `0.537` | `-31.84%` | `57.2%` | `5.22%` | `0.738` |
| `ledoit_wolf_min_var` | `9.64%` | `14.69%` | `0.527` | `-31.89%` | `57.46%` | `5.34%` | `0.741` |
