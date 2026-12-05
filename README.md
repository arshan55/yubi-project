Run the sample evaluation from a clean checkout: `make run`

# Yubi Challenge: Problem 3 — Adversarial Market-Making Agent

A deterministic, integer-tick market-making research prototype with a small price-time-priority exchange simulator, configurable risk controls, baselines, and held-out seeded evaluation. It is designed to be explainable; it is not connected to a live venue.

## Architecture and event flow

```mermaid
flowchart LR
  S[Scenario + seeded agents] --> X[Simulated exchange / LOB]
  X --> E[Market event]
  E --> M[MarketMaker state machine]
  M --> A[Quote actions]
  A --> X
  X --> R[Ledger and metrics]
```

The strategy consumes typed snapshots, computes microprice and a smoothed fair value, estimates volatility online, applies inventory skew and hard risk bounds, then rounds outward to integer ticks. The simulator matches FIFO orders and tracks integer cash and inventory. `make run` works from the checkout root; the Python script fallback works where Make is unavailable.

## Setup and commands

Python 3.11 is the target runtime. Install exact development pins and the package with `make install`, then:

- `make run` — quick reproducible benchmark and console summary.
- `python scripts/run.py bench --full` — 100-seed held-out scenario/opponent/ablation matrix.
- `python scripts/run.py selfplay` — shared-book policy leaderboard.
- `python scripts/run.py calibrate --full` — estimates intensity parameters from training seeds 0–49.
- `python -m pytest` — automated tests (install `requirements-dev.txt`).
- `python -m ruff check src tests` and `python -m mypy --strict src` — lint and type check.
- `docker build -t yubi-mm .`; `docker run --rm yubi-mm` — same quick benchmark.

The Docker image runs the same source-tree entry point and needs no runtime third-party packages.

## Tournament adapter

The strategy has no transport dependency. `ExchangeAdapter` describes the event/send/time boundary; `SimExchangeAdapter` is the working local implementation. `StubTournamentAdapter` is intentionally incomplete. Once the tournament protocol is known, map venue messages into `MarketEvent`, translate `Action` values into the venue schema, and source exchange timestamps from incoming events. For example, a WebSocket adapter can JSON-encode each action and send it through the venue client; endpoint, authentication, heartbeat, sequence, and acknowledgement rules must come from the official protocol. No invented endpoint is included.

## Configuration and reproducibility

`configs/default.yaml` documents units and exchange knobs. Price, flow, and strategy-jitter use independently derived deterministic standard-library random streams. Calibration uses seeds 0–49; held-out reports use seeds 1000–1099. Prices and sizes are integer ticks/lots in the book and ledger. The runtime has no third-party dependencies; `requirements.lock` pins development tools and their direct dependencies, while the Docker base image is pinned. Benchmark output records seeds, a config hash, Python version, and machine platform. Quick metrics are illustrative simulator results, not tournament performance claims.

The simulator assumes one instrument, integer price ticks, lot quantities, FIFO price-time priority, and synthetic public trades. Config keys cover tick/lot sizes, min/max order sizes, position/notional/price-band limits, maker fee in ticks per lot, message and open-order budgets, GLFT priors, flow windows, configurable toxicity weights, jump/cooldown settings, and drawdown limits. Taker fees, live order acknowledgements, and the actual tournament protocol are not available in the assignment PDF.

## Freeze and submission

Review `SUBMISSION.md`, fill personal placeholders, and inspect the exact commit before the cutoff. After all changes, run `git status`, commit the final state, then use `git tag submission <sha>` (or `make freeze`) and copy `git rev-parse HEAD` into the submission. Do not push changes after the stated cutoff. The supplied assessment says Sunday 5:00 PM IST but does not give the calendar date; confirm the date with the coordinator.
