# Design notes

## Fair value and quoting

For trusted touch sizes `q_b`, `q_a`, fair value begins at microprice `m = (a q_b + b q_a)/(q_b+q_a)`. An EWMA smooths the estimate. With no valid two-sided book, the fair-value component uses a supplied last trade, otherwise retains its prior value and decays confidence. The current CLI benchmark does not yet feed last trades.

The quote uses the stated GLFT coefficient equations with per-side exponential intensity fits when enough hit/no-hit observations exist, otherwise the configured priors. It computes a volatility and inventory reservation skew, adds a spread floor, widens monotonically with a composite flow/depth/markout toxicity score, protects the side facing signed flow, reduces displayed size, and pulls on configured jumps or high toxicity. Fair value uses an EWMA of trusted touch microprice, with both minimum and maximum displayed-size filters. Stale fair-value changes are marked for immediate refresh. Prices are rounded outward to integer ticks and separated by at least one tick. Fees are present in exchange configuration, but minimum-edge fee gating is not implemented.

## Simulator and risk assumptions

The LOB stores FIFO queues per price and tests partial fills, cancellation and price-time priority. The benchmark reconstructs a one-event book for each synthetic market event, so queue position does not persist through time and cancel/replace races are not modeled. Ledger cash and inventory are exact integers and fill IDs are idempotent. Inventory bounds clip or suppress each new fill. Mark-to-market drawdown drives a persistent kill switch; an acknowledged reset requires drawdown to recover below half the configured limit.

## Parameter units and limitations

| Parameter | Unit | Source |
|---|---|---|
| tick size | integer venue ticks | `configs/default.yaml` |
| order size | lots | config |
| half spread | ticks | config + volatility term |
| inventory skew | ticks per lot | config |
| volatility | ticks per event | online EWMA |

The single-instrument scope, simulated trade arrivals, missing network/venue latency, no fee-aware edge gate, no persistent queue across synthetic events, and stylized opposing agents limit inference. The tournament adapter protocol is intentionally unimplemented until official wire semantics are supplied. Price, flow, and strategy-jitter streams use independently derived deterministic seeds to keep comparisons reproducible; the delivered runtime uses Python's standard-library RNG rather than NumPy because the available offline environment has no pinned Python 3.11 NumPy wheel.
