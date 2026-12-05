# Benchmark results

Held-out deterministic seeds: [1000, 1001]

Stylized latent price process and synthetic counterparty flow. One-event books enforce FIFO priority against public touch orders, with no persistent queue or network latency.
Treat results as an experimental simulator comparison, not a claim of tournament profitability.
Aggregate strategy rows pool regime/flow cells descriptively; use the per-cell bootstrap intervals below for comparisons within a condition.
PnL is integer tick-lots marked to terminal midpoint. Latency percentiles measure strategy decision time, not adapter or venue latency.
Sharpe is per event and unannualized because simulated event time has no exchange clock rate.
Configured flat maker fee/rebate in ticks per lot is included; taker fees are not modeled.

| Strategy | Mean PnL | 95% CI | Spread capture | Inventory PnL | Fees | Fills | Fill rate | Mean/p95/max abs inv | Markout 1/5/20 | Adverse fills | Max DD | Pulls | Uptime | Sharpe/event | p50/p95/p99/max ns | events/s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| fixed | -17.50 | [-268.00, 233.00] | 218.00 | -235.50 | 0.00 | 109.00 | 0.03 | 5.58/11.00/12 | 1.99/2.03/2.23 | 12.37% | 437.50 | 0.0 | 100.00% | 0.0065 | 1950/2650/2750/9400 | 487819.4 |
| as | -21.00 | [-269.00, 227.00] | 214.50 | -235.50 | 0.00 | 109.00 | 0.03 | 5.58/11.00/12 | 1.95/2.00/2.20 | 15.14% | 438.00 | 0.0 | 100.00% | 0.0061 | 2300/3200/3550/19500 | 446879.4 |
| glft_raw | 251.00 | [-847.00, 1349.00] | 128.00 | 123.00 | 0.00 | 39.00 | 0.01 | 19.00/20.00/20 | 3.36/3.25/4.20 | 22.12% | 930.00 | 0.0 | 100.00% | 0.0063 | 9650/15200/18000/52000 | 97730.7 |
| full | 481.00 | [-486.00, 1448.00] | 416.50 | 64.50 | 0.00 | 91.50 | 0.07 | 8.53/11.50/12 | 2.28/1.63/2.44 | 39.42% | 428.50 | 1284.5 | 35.72% | 0.0252 | 113150/194300/213750/387550 | 9497.0 |

Warning: very few seeds are used; confidence intervals are not reliable for broad inference.
