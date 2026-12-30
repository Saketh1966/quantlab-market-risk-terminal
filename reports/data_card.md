# QuantLab v2 Data Card — Kenneth French Daily Returns

## Source, Terms & Data Audit
- **Source**: Kenneth French Data Library (FF5 Daily Factors + 10 Industry Portfolios)
- **URL**: https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html
- **License / Terms**: `Kenneth French Research Library Public Terms (Academic/Research Use Only)` (completely separate repo from legacy `quantlab`)
- **FF5 Daily CSV (`F-F_Research_Data_5_Factors_2x3_daily.csv`)**: `15,940` trading days (`1963-07-01 .. 2026-10-30`), SHA-256 `6726f60d0a31f183...`, missing sentinels `0`
- **10 Industry Portfolios (`10_Industry_Portfolios_Daily.csv`)**: Value-Weighted Daily table ONLY, `26,360` days (`1926-07-01 .. 2026-10-30`), SHA-256 `df0215dd30c79904...`, missing sentinels `0`
- **Walk-Forward Scope**: Dates `2005-01-01` .. `2026-10-30`, Validation (`2006–2016`), Untouched Held-Out Test (`2017-01-03 .. 2026-10-30`).
- **Research Disclaimer**: Return-only daily portfolio series cannot support real intraday execution or single-stock fills; **no promised profit or trading advice**.
