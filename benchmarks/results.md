# Benchmark results

Held-out deterministic seeds: [1000, 1001, 1002, 1003, 1004, 1005, 1006, 1007, 1008, 1009]
Environment: Python 3.13.0 (tags/v3.13.0:60403a5, Oct  7 2024, 09:38:07) [MSC v.1941 64 bit (AMD64)] | Windows-11-10.0.26200-SP0 | 2000 events/run
Config SHA-256: 5763e8f940fcbb8a5899ecc1fb7ee74f99d9a753b8c53637f68aea2a70f0f1ef
Bootstrap resamples per interval: 50
Matrix: ['quiet', 'trending', 'high_vol'] × ['noise', 'informed', 'momentum', 'all'] × ['fixed', 'as', 'glft_raw', 'full']

Stylized latent price process and synthetic counterparty flow. One-event books enforce FIFO priority against public touch orders, with no persistent queue or network latency.
Treat results as an experimental simulator comparison, not a claim of tournament profitability.
Aggregate strategy rows pool regime/flow cells descriptively; use the per-cell bootstrap intervals below for comparisons within a condition.
PnL is integer tick-lots marked to terminal midpoint. Latency percentiles measure strategy decision time, not adapter or venue latency.
Sharpe is per event and unannualized because simulated event time has no exchange clock rate.
Configured flat maker fee/rebate in ticks per lot is included; taker fees are not modeled.

| Strategy | Mean PnL | 95% CI | Spread capture | Inventory PnL | Fees | Fills | Fill rate | Mean / mean-run p95 / mean-run max abs inv | Markout 1/5/20 | Adverse fills | Mean max DD | Pulls | Uptime | Sharpe/event | Mean-run p50/p95/p99/max ns | events/s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| fixed | -1717.05 | [-3848.90, 62.19] | 403.07 | -2120.12 | 0.00 | 201.53 | 0.12 | 11.28/16.78/18 | 1.95/1.61/0.39 | 35.26% | 5872.55 | 0.0 | 100.00% | -0.0384 | 2009/2762/3738/64815 | 483407.5 |
| as | -1713.37 | [-3845.42, 66.14] | 406.75 | -2120.12 | 0.00 | 201.53 | 0.12 | 11.28/16.78/18 | 1.97/1.64/0.42 | 35.83% | 5872.12 | 0.0 | 100.00% | -0.0384 | 2515/3403/5057/76319 | 388449.2 |
| glft_raw | 11815.24 | [9429.48, 13870.99] | 250.38 | 11564.87 | 0.00 | 36.37 | 0.03 | 17.95/19.97/20 | 9.71/11.10/15.73 | 11.55% | 1832.28 | 0.0 | 100.00% | 0.2885 | 13218/17482/29838/217349 | 73345.6 |
| full | 7633.29 | [5381.19, 9979.35] | 822.77 | 6810.52 | 0.00 | 86.62 | 0.22 | 11.09/12.78/14 | 6.51/6.60/6.44 | 28.88% | 2099.91 | 1254.1 | 36.41% | 0.1531 | 107435/184128/258876/1748680 | 10283.2 |

## Scenario/opponent slices

CI resampling is within each scenario/opponent seed group.

| Strategy | Regime | Flow | Seeds | Mean PnL | Bootstrap 95% CI | Worst max inventory | Worst drawdown |
|---|---|---|---:|---:|---:|---:|---:|
| fixed | quiet | noise | 10 | 230.50 | [48.80, 405.10] | 20 | 508.00 |
| as | quiet | noise | 10 | 230.80 | [50.80, 405.20] | 20 | 506.00 |
| glft_raw | quiet | noise | 10 | 343.90 | [-67.70, 787.80] | 20 | 1700.00 |
| full | quiet | noise | 10 | 630.00 | [282.00, 974.20] | 14 | 732.00 |
| fixed | quiet | informed | 10 | 170.00 | [-121.20, 571.30] | 20 | 1299.00 |
| as | quiet | informed | 10 | 185.10 | [-107.00, 586.70] | 20 | 1299.00 |
| glft_raw | quiet | informed | 10 | -44.50 | [-431.70, 466.60] | 20 | 1740.00 |
| full | quiet | informed | 10 | 291.30 | [67.00, 585.10] | 18 | 870.00 |
| fixed | quiet | momentum | 10 | 125.50 | [-76.60, 276.90] | 20 | 1114.00 |
| as | quiet | momentum | 10 | 121.40 | [-81.20, 272.10] | 20 | 1114.00 |
| glft_raw | quiet | momentum | 10 | 329.80 | [-109.50, 688.70] | 20 | 1700.00 |
| full | quiet | momentum | 10 | 489.40 | [184.50, 839.00] | 15 | 758.00 |
| fixed | quiet | all | 10 | 136.00 | [-390.40, 525.00] | 20 | 1519.00 |
| as | quiet | all | 10 | 136.00 | [-390.40, 525.00] | 20 | 1519.00 |
| glft_raw | quiet | all | 10 | 318.70 | [-230.40, 674.80] | 20 | 1700.00 |
| full | quiet | all | 10 | 120.80 | [-162.90, 348.20] | 20 | 1275.00 |
| fixed | trending | noise | 10 | 3024.60 | [-7889.90, 10815.40] | 20 | 23551.00 |
| as | trending | noise | 10 | 3026.20 | [-7893.50, 10820.80] | 20 | 23551.00 |
| glft_raw | trending | noise | 10 | 38363.20 | [38001.90, 38886.30] | 20 | 80.00 |
| full | trending | noise | 10 | 31466.90 | [28321.00, 33821.00] | 20 | 82.00 |
| fixed | trending | informed | 10 | 19849.70 | [16891.90, 22643.80] | 20 | 496.00 |
| as | trending | informed | 10 | 19863.30 | [16903.10, 22660.20] | 20 | 496.00 |
| glft_raw | trending | informed | 10 | 38590.20 | [38228.20, 39032.10] | 20 | 80.00 |
| full | trending | informed | 10 | 37854.90 | [37333.00, 38564.40] | 20 | 80.00 |
| fixed | trending | momentum | 10 | -16101.20 | [-22394.00, -9725.00] | 20 | 25982.00 |
| as | trending | momentum | 10 | -16102.30 | [-22394.60, -9726.20] | 20 | 25982.00 |
| glft_raw | trending | momentum | 10 | 37875.80 | [37447.70, 38446.20] | 20 | 80.00 |
| full | trending | momentum | 10 | -3518.90 | [-11480.70, 3901.90] | 20 | 19770.00 |
| fixed | trending | all | 10 | -32902.40 | [-34408.90, -32038.50] | 20 | 36986.00 |
| as | trending | all | 10 | -32902.40 | [-34408.90, -32038.50] | 20 | 36986.00 |
| glft_raw | trending | all | 10 | 22247.60 | [19092.50, 24613.30] | 20 | 170.00 |
| full | trending | all | 10 | 22396.80 | [7771.20, 32817.30] | 20 | 13738.00 |
| fixed | high_vol | noise | 10 | 2107.70 | [872.10, 2898.00] | 20 | 4011.00 |
| as | high_vol | noise | 10 | 2111.70 | [875.60, 2895.10] | 20 | 4006.00 |
| glft_raw | high_vol | noise | 10 | 978.20 | [-1378.10, 1990.30] | 20 | 6780.00 |
| full | high_vol | noise | 10 | 1299.40 | [412.40, 2198.60] | 20 | 3808.00 |
| fixed | high_vol | informed | 10 | 531.80 | [-700.80, 2532.20] | 20 | 6191.00 |
| as | high_vol | informed | 10 | 546.80 | [-684.40, 2548.40] | 20 | 6189.00 |
| glft_raw | high_vol | informed | 10 | -137.50 | [-2032.30, 1489.00] | 20 | 8080.00 |
| full | high_vol | informed | 10 | 231.90 | [-984.50, 1352.80] | 20 | 5562.00 |
| fixed | high_vol | momentum | 10 | 878.00 | [-181.60, 2011.60] | 20 | 4700.00 |
| as | high_vol | momentum | 10 | 878.10 | [-179.50, 2014.10] | 20 | 4698.00 |
| glft_raw | high_vol | momentum | 10 | 1401.10 | [-728.40, 3361.70] | 20 | 6940.00 |
| full | high_vol | momentum | 10 | -243.50 | [-1116.60, 1204.10] | 20 | 5562.00 |
| fixed | high_vol | all | 10 | 1345.20 | [-591.50, 2815.00] | 20 | 6713.00 |
| as | high_vol | all | 10 | 1344.90 | [-591.70, 2814.80] | 20 | 6713.00 |
| glft_raw | high_vol | all | 10 | 1516.40 | [-536.90, 2902.60] | 20 | 6780.00 |
| full | high_vol | all | 10 | 580.50 | [-815.60, 1279.70] | 20 | 6780.00 |

Warning: very few seeds are used; confidence intervals are not reliable for broad inference.
