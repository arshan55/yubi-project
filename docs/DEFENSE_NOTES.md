# Defense notes

1. Why a simple state machine? It is inspectable and deterministic under replay.
2. Why integer ticks? Exact matching and accounting avoid float drift.
3. Why microprice? It weights the touch by opposing displayed size; it is a fair-value input, not a guaranteed alpha.
4. Why smooth fair value? It reduces quote churn from transient book changes.
5. Why cap inventory skew? The cap bounds how far a malformed inventory or config can move quotes.
6. Why GLFT-inspired quotes? They expose interpretable intensity/risk coefficients; the current operational quote rule is deliberately simpler than calibrated GLFT.
7. Why retain A-S baseline? It offers a familiar inventory-risk reference.
8. Why no VPIN? Its predictive value is contested; this agent uses normalized OFI, signed trade flow, touch imbalance, fill markouts, and depth/spread shocks instead.
9. How is volatility estimated? Jump-clipped EWMA of fair-value changes, measured in ticks/event.
10. How are fills modeled? Synthetic counterparties send marketable limit orders through a FIFO book; public touch orders join ahead of our quotes and partial fills are possible.
11. Is queue position realistic? Only within one event. The book is rebuilt each event, so persistent queue position and cancel/replace races are not modeled.
12. How is PnL computed? Cash plus terminal inventory marked to terminal midpoint.
13. How are duplicate fills handled? Fill IDs are retained in an idempotency set.
14. How are ticks validated? Quote generation uses integer floor/ceil; config currently assumes the tick is the integer unit.
15. How are empty books handled? The fair-value tracker retains a prior value with decaying confidence, or emits no quote if none exists.
16. What does risk do at the position/notional limit? It suppresses exposure-increasing quotes; the simulator adapter also reserves capacity for open same-side orders.
17. What happens at 10× event rate? Profile allocations and dispatch first; then bound queues and isolate hot matching logic.
18. How to halve the risk limit? Change `exchange.position_limit` in YAML.
19. How to change tick size? Change `exchange.tick_size`; a venue adapter must also convert external prices correctly.
20. What if maker fees are negative? `maker_fee_ticks` adjusts the raw edge floor; a rebate never reduces the configured `min_edge_ticks` floor.
21. What if latency target is 5 ms? Measure adapter and strategy separately; reported local event latency is only strategy decision time.
22. How avoid overfitting? Use held-out deterministic seeds; broader unseen regime validation remains incomplete.
23. Why no deep RL? The small simulator and safety needs favor an explainable rule policy.
24. What is the weakest assumption? The fill model rebuilds the book each event; queue competition is shallow, although informed and momentum flows are present synthetically.
25. What would be the first tournament change? Implement the official protocol adapter and confirm semantics, limits, fees, and timestamps.

## Modify the constraint drills

- **5 ms decision budget:** set a 5,000,000 ns acceptance target in the latency check and profile `MarketMaker.on_book` in `strategy/maker.py`; exclude transport time from this check and measure it separately in the real adapter.
- **Negative maker fee/rebate:** change `exchange.maker_fee_ticks` in the venue YAML, then add fee-adjusted minimum-edge gating in `strategy/maker.py`; reconciliation is already in `analytics/benchmark.py` and `sim/exchange.py`.
- **Different tick size:** update `exchange.tick_size`; convert wire prices to internal integer ticks in `adapter/tournament_stub.py` and convert actions back there. The current simulator's prices are already expressed in integer ticks.
- **Half the position cap:** change `exchange.position_limit`; strategy quote sizing is in `strategy/maker.py`, and adapter worst-case resting-size checks are in `adapter/sim.py`.
- **Hidden liquidity / top-of-book only:** set `exchange.counterparty_visible` false and limit snapshot mapping in the tournament adapter; `strategy/fair_value.py` already falls back when depth is absent.
- **10× event rate:** first profile `analytics/benchmark.py` and `sim/orderbook.py`; replace repeated best-price scans with maintained best-price indexes, bound event history used for latency percentiles, then isolate I/O from the strategy worker.
- **Tighter message or order limits:** change `exchange.max_messages_per_interval`, `exchange.interval_events`, and `exchange.max_open_orders`; enforcement lives in `strategy/maker.py` and `adapter/sim.py`.
- **Official wire protocol:** implement event decoding, acknowledgements, timestamps, and action encoding in `adapter/tournament_stub.py` only after the coordinator supplies the schema.
