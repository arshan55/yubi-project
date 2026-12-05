# Design notes

## Fair value and quoting

For trusted touch sizes `q_b`, `q_a`, fair value begins at microprice `m = (a q_b + b q_a)/(q_b+q_a)`. An EWMA smooths the estimate. With no valid two-sided book, the fair-value component uses a supplied last trade, otherwise retains its prior value and decays confidence. The current CLI benchmark does not yet feed last trades.

The quote uses the stated GLFT coefficient equations with per-side exponential intensity fits when enough hit/no-hit observations exist, otherwise the configured priors. It computes a volatility and inventory reservation skew, applies a fee-aware minimum edge, widens monotonically with configurable flow/depth/markout toxicity weights, protects the side facing signed flow, reduces displayed size, and pulls on configured jumps or high toxicity. Fair value uses an EWMA of trusted touch microprice, with both minimum and maximum displayed-size filters. Stale fair-value changes are marked for immediate refresh. Prices are rounded outward to integer ticks and separated by at least one tick.

## Simulator and risk assumptions

The LOB stores FIFO queues per price and tests partial fills, cancellation and price-time priority. The benchmark reconstructs a one-event book for each synthetic market event, so queue position does not persist through time and cancel/replace races are not modeled. Ledger cash and inventory are exact integers and fill IDs are idempotent. Strategy and simulator adapter enforce position bounds; the adapter reserves worst-case same-side open quantity and applies position-notional and open-order caps. Mark-to-market drawdown drives a persistent kill switch; an acknowledged reset requires drawdown to recover below half the configured limit.

## Parameter units and limitations

| Parameter | Unit | Source |
|---|---|---|
| tick size | integer venue ticks | `configs/default.yaml` |
| order size | lots | config |
| maximum open orders | orders | `exchange.max_open_orders` |
| maximum position notional | tick-lots | `exchange.max_notional_ticks_lots` |
| half spread | ticks | config + volatility term |
| inventory skew | ticks per lot | config |
| volatility | ticks per event | online EWMA |
| toxicity component weights | normalized dimensionless weights | `strategy.tox_*_weight` |
| toxicity spread and size multipliers | dimensionless | `strategy.tox_spread_multiplier`, `strategy.tox_size_reduction` |

The single-instrument scope, simulated trade arrivals, missing network/venue latency, no persistent queue across synthetic events, and stylized opposing agents limit inference. The tournament adapter protocol is intentionally unimplemented until official wire semantics are supplied. Price, flow, and strategy-jitter streams use independently derived deterministic seeds to keep comparisons reproducible; the delivered runtime uses Python's standard-library RNG rather than NumPy because the available offline environment has no pinned Python 3.11 NumPy wheel.
