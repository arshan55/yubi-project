# Tournament-style self-play leaderboard

Seeds: [1000, 1001, 1002, 1003, 1004, 1005, 1006, 1007, 1008, 1009]
All policies quote simultaneously into the same FIFO books; outcomes are synthetic and not tournament forecasts.

| Rank | Policy | Mean PnL | 95% bootstrap CI | Fills | Mean abs inventory | Worst max inventory |
|---:|---|---:|---:|---:|---:|---:|
| 1 | full | 411.90 | [-538.60, 1498.10] | 49.00 | 14.04 | 20 |
| 2 | as | 292.20 | [-469.20, 1048.90] | 68.20 | 7.32 | 20 |
| 3 | fixed | 138.60 | [-808.20, 1138.90] | 22.60 | 13.58 | 20 |
| 4 | aggressive | -456.50 | [-1700.50, 682.70] | 49.30 | 17.43 | 20 |
| 5 | penny | -537.60 | [-1881.50, 753.60] | 177.80 | 19.75 | 20 |
