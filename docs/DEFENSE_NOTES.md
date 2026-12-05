# Defense notes

1. Why a simple state machine? It is inspectable and deterministic under replay.
2. Why integer ticks? Exact matching and accounting avoid float drift.
3. Why microprice? It weights the touch by opposing displayed size; it is a fair-value input, not a guaranteed alpha.
4. Why smooth fair value? It reduces quote churn from transient book changes.
5. Why cap inventory skew? The cap bounds how far a malformed inventory or config can move quotes.
6. Why GLFT-inspired quotes? They expose interpretable intensity/risk coefficients; the current operational quote rule is deliberately simpler than calibrated GLFT.
7. Why retain A-S baseline? It offers a familiar inventory-risk reference.
8. Why no VPIN? This prototype uses no claim of reliable VPIN prediction; robust flow features remain future work.
9. How is volatility estimated? Jump-clipped EWMA of fair-value changes, measured in ticks/event.
10. How are fills modeled? The quick runner uses probabilistic hits; the separate LOB tests FIFO matching.
11. Is queue position realistic? FIFO is represented in the book, but the quick benchmark does not model own queue position.
12. How is PnL computed? Cash plus terminal inventory marked to terminal midpoint.
13. How are duplicate fills handled? Fill IDs are retained in an idempotency set.
14. How are ticks validated? Quote generation uses integer floor/ceil; config currently assumes the tick is the integer unit.
15. How are empty books handled? The fair-value tracker retains a prior value with decaying confidence, or emits no quote if none exists.
16. What does risk do at the position limit? It suppresses new quotes that increase exposure.
17. What happens at 10× event rate? Profile allocations and dispatch first; then bound queues and isolate hot matching logic.
18. How to halve the risk limit? Change `exchange.position_limit` in YAML.
19. How to change tick size? Change `exchange.tick_size`; a venue adapter must also convert external prices correctly.
20. What if maker fees are negative? Fee-aware minimum-edge gating is not implemented; add it before live use.
21. What if latency target is 5 ms? Measure adapter and strategy separately; reported local event latency is only strategy decision time.
22. How avoid overfitting? Use held-out deterministic seeds; broader unseen regime validation remains incomplete.
23. Why no deep RL? The small simulator and safety needs favor an explainable rule policy.
24. What is the weakest assumption? Fill model realism; queue competition and informed flow are absent from quick benchmark.
25. What would be the first tournament change? Implement the official protocol adapter and confirm semantics, limits, fees, and timestamps.

Constraint drills: spread → `strategy.base_half_spread_ticks`; inventory cap → `exchange.position_limit`; size → `strategy.max_quote_size`; tick conversion → adapter and `types.py`; venue transport → `adapter/tournament_stub.py`.
