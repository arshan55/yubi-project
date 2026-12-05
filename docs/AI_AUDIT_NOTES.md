# AI audit notes

## Confirmed incident — slotted price process omitted RNG field

- Generated: a slotted `PriceProcess` assigned `self.rng` in `__post_init__` without declaring that attribute.
- Symptom: first benchmark run raised `AttributeError: 'PriceProcess' object has no attribute 'rng'`.
- Root cause: `slots=True` prevents dynamic attributes.
- Fix: declared `rng` as an `init=False` dataclass field.
- Regression: `test_price_process_is_seeded_and_advances` constructs two instances and compares their event sequences.

Candidate review should specifically check: the GLFT formula’s parameter convention against the challenge source, whether end-of-run inventory marking masks adverse selection, and that the one-event FIFO fill harness is not described as a persistent queue-accurate simulator.

## Confirmed incident — stale flow-skew variable after directional defense change

- Generated: refactored toxicity flow handling into separate bid/ask protection but left the old `skew += flow_skew` reference in place.
- Symptom: the market-maker test and quick run raised `NameError` during quote generation.
- Root cause: the new defensive logic no longer defined a shared `flow_skew` variable.
- Fix: removed the obsolete reference; directional protection is applied directly to bid and ask prices.
- Regression: `test_positive_buy_flow_protects_ask_more_than_bid` exercises quote generation and side selection.

## Test correction — rate-limit scenario correctly triggered the jump guard first

- Generated: the initial rate-limit test moved the book by ten ticks, which legitimately activated the higher-priority volatility pull before ordinary quote throttling.
- Symptom: the test received a pull quote and incorrectly expected the previous live quote.
- Root cause: the test combined two independent behaviors instead of isolating the configured message budget.
- Fix: use a one-tick move that changes the quote without tripping the jump threshold.
- Regression: `test_message_rate_limit_preserves_last_quote` now isolates rate limiting; `test_large_price_jump_pulls_quotes` covers the higher-priority safety pull.

## Confirmed incident — flow-side protection rounded away at integer ticks

- Generated: initial directional protection used a sub-tick adjustment that could be hidden by outward tick rounding.
- Symptom: `test_positive_buy_flow_protects_ask_more_than_bid` showed identical one-tick movement on both sides despite positive buy flow.
- Root cause: the protection scale was too small relative to the integer tick grid and spread widening.
- Fix: added a documented configurable directional protection scale and applied it before outward rounding.
- Regression: the same test now verifies the exposed ask retreats farther than the bid.

## Confirmed incident — container report directory was root-owned

- Generated: Docker copied the host `benchmarks/` directory into the image before switching to the non-root user.
- Symptom: the first run could not overwrite copied files; after removing them, the retry could not create `benchmarks/` under root-owned `/app`.
- Root cause: the non-root user had no writable benchmark output directory.
- Fix: stopped copying generated results and created `/app/benchmarks` owned by `appuser` before switching users.
- Regression: rebuild the image and run the default command as `appuser`, verifying successful reports and exit status 0.

## Confirmed incident — fill side was counted as both a hit and a miss

- Generated: benchmark intensity sampling recorded a successful fill and then unconditionally added a no-fill observation for that same side/event.
- Symptom: each filled quote was double-weighted in the online A/k regression, with contradictory hit and miss labels.
- Root cause: fill outcomes and the later no-fill loop were not reconciled by side.
- Fix: track filled sides per event and record exactly one outcome for each quoted side.
- Regression: `test_benchmark_records_one_intensity_outcome_per_quoted_side` bounds observation count; intensity estimator synthetic recovery remains covered.

## Confirmed incident — zero remaining capacity still emitted a one-lot quote

- Generated: toxicity size reduction was clamped to at least one before applying position capacity, and zero capacity was not treated as a quote suppression condition.
- Symptom: an over-limit inventory state could still produce a one-lot quote on the exposure-increasing side.
- Root cause: quote quantity and position capacity were combined with an incorrect shared `max(1, ...)` clamp.
- Fix: calculate bid and ask capacities independently, cap each nominal size, and emit no side when capacity is zero.
- Regression: `test_out_of_bound_inventory_suppresses_exposure_increasing_quote`; scenario-level position assertion also checks bounded fills.

## Test correction — inventory test replayed a duplicate sequence

- Generated: the inventory-bound test reused the identical snapshot after duplicate-sequence rejection was added.
- Symptom: the second assertion observed a defensive pull instead of the position-limit behavior it intended to test.
- Root cause: the test did not advance sequence/time for a new market event.
- Fix: create a new snapshot with a higher sequence.
- Regression: the corrected test now reaches the inventory check; separate duplicate-event tests retain coverage of idempotent rejection.

## Confirmed incident — rate limiter could retain a quote after a drawdown halt

- Generated: ordinary quote updates and a risk-triggered pull used the same rate-limit branch, which could return the previous live quote when the message budget was exhausted.
- Symptom: inspection of the kill-switch path showed a halted maker could return its last bid and ask instead of the required pull.
- Root cause: rate limiting treated a risk cancellation like a discretionary quote adjustment.
- Fix: risk-halt pulls bypass the strategy's ordinary quote-update throttle so the adapter can issue cancellations immediately.
- Regression: `test_inv6_drawdown_kill_halts_until_explicit_recovery` fills the message budget, halts the maker, and verifies both sides are pulled.

## Confirmed documentation incident — fill model was described as probabilistic

- Generated: defense notes said the quick runner used probabilistic fill hits and omitted informed flow.
- Symptom: `run_seed` inspection showed marketable counterparty orders matching against a one-event FIFO book, with synthetic informed and momentum profiles.
- Root cause: the documentation retained an earlier simulator description after the benchmark fill path changed.
- Fix: describe the one-event FIFO queue and its limits; state that informed flow is synthetic and present.
- Regression: reviewed the defense-note statements against `analytics/benchmark.py` and the report caveat.

## Confirmed incident — configured maker fees did not affect quote edges

- Generated: exchange fees were included in ledger PnL, but the quote builder used only the fee-free `min_edge_ticks` floor.
- Symptom: positive maker fees could reduce realized edge below the configured minimum even though accounting was correct.
- Root cause: quote construction and ledger accounting were implemented separately without a fee-edge bridge.
- Fix: raise the raw quote-edge floor by positive maker fees, keep the configured minimum under rebates, and suppress a side if the final price-band clamp violates the net edge.
- Regression: `test_fee_aware_edge_and_notional_limit_are_enforced` covers positive fees, negative fees, and notional suppression.

## Confirmed incident — toxicity score weights were code constants

- Generated: composite toxicity and its trade-flow/OFI blend used fixed numerical weights in `MarketMaker.on_book`.
- Symptom: scenario tuning could not inspect or change the relative contribution of flow, imbalance, markout, and shocks from YAML.
- Root cause: the initial implementation placed documented defaults directly in strategy code.
- Fix: move component and subcomponent weights, spread multiplier, size reduction, and skew cap into validated strategy configuration.
- Regression: config loading and behavioral toxicity/widening tests exercise the configurable defaults.

## Confirmed reporting incident — active quote sides were counted as messages

- Generated: benchmark `messages_per_event` incremented for each non-empty side on every event, even when the quote had not changed.
- Symptom: the report overstated actual quote-update traffic and did not correspond to the rate limiter's logical update count.
- Root cause: live quote presence was used as a proxy for emitted updates.
- Fix: count changes in the bid/ask/size payload; treat the paired quote snapshot as one logical message batch, consistent with `ExchangeAdapter.send`.
- Regression: message-rate limits are checked at both the strategy state and simulator adapter boundaries.

## Confirmed benchmark incident — noise-only flow included momentum traders

- Generated: the benchmark passed a 5% momentum probability to the `noise` counterparty profile.
- Symptom: the opponent label and matrix description implied pure random noise, but those runs contained directional child-order behavior.
- Root cause: a nonzero default was reused for every profile outside the explicit momentum/all set.
- Fix: set momentum probability to zero unless the requested profile is `momentum` or `all`.
- Regression: the opponent parameter mapping is explicit in `analytics/benchmark.py`; rerun the complete held-out matrix after this correction.
