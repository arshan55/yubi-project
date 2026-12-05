Submission Header: Problem 3 — Adversarial Market-Making Agent
Candidate Name: [Full Name]
Institution & Roll Identifier: [College Name | Roll Number]
GitHub Repository Link: [URL]
Target Commit Hash: [Exact 7-to-40 character SHA]

1. Problem Definition
Build an explainable market maker for a continuous single-instrument limit order book that seeks spread capture while limiting inventory and adverse-selection exposure. The local simulator is a research proxy, not the tournament venue.

2. Solution Approach with usecase
The CLI runs a seeded exchange, receives book events, computes quotes, matches simulated flow, reconciles the ledger, and prints benchmark metrics. Integer ticks/lots preserve exact accounting. A compact GLFT-inspired reservation-price/spread rule is bounded by risk controls; configurations are explicit so venue conventions can be changed.

3. User Interface Design
CLI benchmark summary and Markdown/JSON report. No graphical UI is applicable.

4. System Architecture & Technical Approach
Typed event/action boundary separates strategy and transport. The simulator uses price-level queues and deterministic event processing. Microprice weights opposite-side touch sizes; EWMA volatility is estimated online. See `docs/DESIGN.md` for equations, assumptions, and limits.

5. Invariants, Concurrency & Edge Conditions
Named INV1–INV8 regressions cover position bounds including pending same-side size, non-crossed quotes, integer tick/lot and order-size bounds, deterministic trace hashes, idempotent fills and exact ledger arithmetic, drawdown halt/recovery pulls, message/open-order limits, and measured latency percentiles. Hypothesis generates books and matching orders. Venue acknowledgements, cancel-in-flight races, and production transport latency remain untested because the tournament protocol is unavailable.

6. Empirical Benchmarks & Performance Metrics
See `benchmarks/results.md` for measured local simulator results, seeds, and runtime. Results are descriptive of this simulator only; they do not establish profitability against the tournament or out-of-sample production markets.

7. Trade-Off Analysis & Scalability Limits
The clear Python event loop and FIFO structures favor auditability over throughput. At 10× event volume, profiling should first measure event dispatch and per-event allocation; a bounded message queue and compiled matching hot path are possible next steps. One instrument and simplified flow limit external validity.

8. AI Assistance Audit Log (Mandatory)
OpenAI Codex was used for implementation. [Candidate: confirm any other AI tools used.] Genuine AI-generated defects and fixes are recorded in `docs/AI_AUDIT_NOTES.md`; no incidents will be invented. See that file for the audit status.
