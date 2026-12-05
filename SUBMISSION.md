Submission Header: Problem 3 — Adversarial Market-Making Agent
Candidate Name: ARSHAN KHAN
Institution & Roll Identifier: VIT Bhopal University
GitHub Repository Link: [https://github.com/arshan55/yubi-project]
Target Commit Hash: dadd9f3032dd9b8b3284577607818e0dd55d886a

1. Problem Definition
Build an explainable market maker for a continuous single-instrument limit order book that seeks spread capture while limiting inventory and adverse-selection exposure. The local simulator is a research proxy, not the tournament venue.

2. Solution Approach with usecase
The CLI runs a seeded exchange, receives book events, computes quotes, matches simulated flow, reconciles the ledger, and prints benchmark metrics. Integer ticks/lots preserve exact accounting. A compact GLFT-inspired reservation-price/spread rule is bounded by risk controls; configurations are explicit so venue conventions can be changed.

3. User Interface Design
CLI benchmark summary and Markdown/JSON report. No graphical UI is applicable.

4. System Architecture & Technical Approach
Typed event/action boundary separates strategy and transport. FIFO queues model price-time matching. Microprice weights opposing touch sizes; EWMA volatility and per-side A/k fill intensity update online. With δ=1, GLFT uses c1=ln(1+γ/k)/γ and c2=√[γ(1+γ/k)^(k/γ+1)/(2Ak)]. Reservation skew is clip(c2σ+βq); half-spread is max(c1+0.5c2σ, min-edge+positive fee), widened by configurable toxicity. Outward tick rounding preserves edge.

5. Invariants, Concurrency & Edge Conditions
Named INV1–INV8 regressions cover position bounds including pending same-side size, non-crossed quotes, integer tick/lot and order-size bounds, deterministic trace hashes, idempotent fills and exact ledger arithmetic, drawdown halt/recovery pulls, message/open-order limits, and measured latency percentiles. Hypothesis generates books and matching orders. Strategy decisions are single-threaded and replayable; benchmark cells are independent processes. Venue acknowledgements, cancel-in-flight races, and production transport latency remain untested because the tournament protocol is unavailable.

6. Empirical Benchmarks & Performance Metrics
The current bounded held-out evaluation uses seeds 1000–1009, 2,000 events per run, 3 regimes (quiet, trending, high volatility), 4 opponent profiles (noise, informed, momentum, mixed/adversarial), and 4 strategies (fixed spread, Avellaneda–Stoikov, raw GLFT, and full policy): 48 cells and 480 runs total. Across this grid, mean PnL was 7,633 tick-lots for the full policy, 11,815 for raw GLFT, −1,717 for fixed spread, and −1,713 for Avellaneda–Stoikov. The full policy's average absolute inventory was 11.09 lots versus 17.95 for raw GLFT; the raw GLFT policy therefore had higher PnL in this sample alongside higher inventory exposure. These pooled descriptive results are exploratory, rely on only 10 seeds and 50 bootstrap resamples, and do not establish profitability. This is a bounded evaluation, not the full 6-regime × 8-opponent × 11-policy matrix. See `benchmarks/results.md` for per-cell intervals, latency, fill, markout, and runtime metrics. Results are limited to this stylized simulator and do not establish performance against the tournament or out-of-sample production markets.

7. Trade-Off Analysis & Scalability Limits
The single-instrument Python event loop favors auditability over throughput. At 10× load, `OrderBook.place` best-price scans and per-event list/markout allocation are the hot paths; maintained best-price indexes, bounded rolling statistics, and a separate I/O worker are the remediation. Event-time Sharpe is unannualized, and one-event books omit persistent queue competition.

8. AI Assistance Audit Log (Mandatory)
OpenAI Codex was used during implementation. One generated defect allowed a one-lot quote on the exposure-increasing side even when inventory capacity was zero: a minimum-size clamp ran before the risk-capacity check. I diagnosed the ordering error, changed bid and ask sizing to apply independent capacity caps, and suppress a side when its capacity is zero. The regression test `test_out_of_bound_inventory_suppresses_exposure_increasing_quote` verifies the fix. Other AI tools used: none.
