"""Deterministic market-maker state machine."""

import math
import random
from collections import deque
from dataclasses import dataclass, field

from mmagent.config import AppConfig
from mmagent.strategy.fair_value import FairValue
from mmagent.strategy.glft import coefficients
from mmagent.strategy.intensity import IntensityEstimator
from mmagent.strategy.risk import RiskManager
from mmagent.strategy.volatility import Volatility
from mmagent.types import BookSnapshot, Quote


@dataclass(slots=True)
class MarketMaker:
    config: AppConfig
    ablation: str = "full"
    inventory: int = 0
    pnl_ticks_lots: int = 0
    fair: FairValue = field(init=False)
    volatility: Volatility = field(init=False)
    risk: RiskManager = field(init=False)
    last_quote_fair: float | None = None
    last_quote: Quote | None = None
    halted_until: int = 0
    event_count: int = 0
    flow: deque[int] = field(default_factory=deque)
    prior_book: BookSnapshot | None = None
    fill_markouts: dict[str, deque[float]] = field(default_factory=dict)
    toxicity: float = 0.0
    rng: random.Random = field(init=False)
    intensity: IntensityEstimator = field(init=False)
    message_events: deque[int] = field(default_factory=deque)
    last_sequence: int = -1
    last_timestamp_ns: int = -1
    prior_spread: int | None = None
    depth_shock: bool = False
    spread_shock: bool = False
    flow_score: float = 0.0
    ofi: float = 0.0
    touch_imbalance: float = 0.0
    markout_ewma: float = 0.0
    sigma_estimate: float = 0.0

    def __post_init__(self) -> None:
        self.config.validate()
        self.fair = FairValue(
            self.config.strategy.ewma_alpha,
            self.config.strategy.trust_size,
            self.config.strategy.max_trust_size,
        )
        self.volatility = Volatility(
            self.config.strategy.ewma_alpha, self.config.strategy.volatility_jump_ticks
        )
        self.risk = RiskManager(
            self.config.exchange.position_limit, self.config.strategy.drawdown_limit_ticks
        )
        self.rng = random.Random(self.config.strategy.seed)
        self.intensity = IntensityEstimator(
            self.config.strategy.intensity_a, self.config.strategy.intensity_k
        )

    def record_trade(self, aggressor_sign: int) -> None:
        """Record public trade direction (+1 buy initiated, -1 sell initiated)."""
        self.flow.append(1 if aggressor_sign > 0 else -1)
        while len(self.flow) > self.config.strategy.flow_window:
            self.flow.popleft()

    def record_fill(self, side: str, markout: float) -> None:
        """Record signed markout; positive means favorable to the maker."""
        self.fill_markouts.setdefault(side, deque(maxlen=64)).append(markout)

    def on_book(self, book: BookSnapshot, last_trade: float | None = None) -> Quote:
        if (
            not isinstance(book.sequence, int)
            or not isinstance(book.timestamp_ns, int)
            or book.sequence <= self.last_sequence
            or book.timestamp_ns < self.last_timestamp_ns
            or any(
                not isinstance(x.price, int)
                or not isinstance(x.size, int)
                or x.price <= 0
                or x.price > 2**53
                or x.size < 0
                for level in (*book.bids, *book.asks)
                for x in (level,)
            )
        ):
            return Quote(None, None, 0, 0, "corrupt_or_duplicate_event")
        if (
            book.best_bid is not None
            and book.best_ask is not None
            and book.best_bid >= book.best_ask
        ):
            return Quote(None, None, 0, 0, "crossed_input_book")
        self.last_sequence = book.sequence
        self.last_timestamp_ns = book.timestamp_ns
        self.event_count += 1
        fv = self.fair.update(book, last_trade)
        if fv is None or not math.isfinite(fv):
            return Quote(None, None, 0, 0, "no_valid_fair_value")
        sigma = self.volatility.update(
            self.fair.observation if self.fair.observation is not None else fv
        )
        self.sigma_estimate = sigma
        s = self.config.strategy
        flow_score = sum(self.flow) / max(1, len(self.flow)) if self.ablation != "no_flow" else 0.0
        self.flow_score = flow_score
        ofi = 0.0
        self.depth_shock = False
        self.spread_shock = False
        if self.prior_book is not None:
            old, new = self.prior_book, book
            ob, nb = old.best_bid, new.best_bid
            oa, na = old.best_ask, new.best_ask
            old_bq = sum(x.size for x in old.bids if x.price == ob and ob is not None)
            new_bq = sum(x.size for x in new.bids if x.price == nb and nb is not None)
            old_aq = sum(x.size for x in old.asks if x.price == oa and oa is not None)
            new_aq = sum(x.size for x in new.asks if x.price == na and na is not None)
            old_depth = old_bq + old_aq
            new_depth = new_bq + new_aq
            self.depth_shock = old_depth > 0 and new_depth < 0.5 * old_depth
            new_spread = (na - nb) if na is not None and nb is not None else None
            self.spread_shock = (
                self.prior_spread is not None
                and new_spread is not None
                and new_spread > max(self.prior_spread + 2, 2 * self.prior_spread)
            )
            bid_delta = (
                new_bq
                if nb is not None and ob is not None and nb > ob
                else (-old_bq if nb is not None and ob is not None and nb < ob else new_bq - old_bq)
            )
            ask_delta = (
                new_aq
                if na is not None and oa is not None and na < oa
                else (-old_aq if na is not None and oa is not None and na > oa else new_aq - old_aq)
            )
            ofi = (bid_delta - ask_delta) / max(1, old_bq + old_aq + new_bq + new_aq)
        self.prior_spread = (
            book.best_ask - book.best_bid
            if book.best_bid is not None and book.best_ask is not None
            else None
        )
        self.prior_book = book
        self.ofi = ofi
        markouts = [v for values in self.fill_markouts.values() for v in values]
        markout_ewma = 0.0
        if markouts and self.ablation != "no_markout":
            for markout in markouts:
                markout_ewma = s.ewma_alpha * markout + (1.0 - s.ewma_alpha) * markout_ewma
        negative_markout = max(0.0, -markout_ewma)
        self.markout_ewma = markout_ewma
        size_imbalance = 0.0
        if book.bids and book.asks:
            bq = sum(max(0, x.size) for x in book.bids[:5])
            aq = sum(max(0, x.size) for x in book.asks[:5])
            size_imbalance = (bq - aq) / max(1, bq + aq)
        self.touch_imbalance = size_imbalance
        signal_weight = s.tox_tradeflow_weight + s.tox_ofi_weight
        flow_toxicity = min(
            1.0,
            (s.tox_tradeflow_weight * abs(flow_score) + s.tox_ofi_weight * abs(ofi))
            / signal_weight,
        )
        jump = self.volatility.last_was_jump
        shock_score = float(self.depth_shock or self.spread_shock)
        total_toxicity_weight = (
            s.tox_flow_weight + s.tox_imbalance_weight + s.tox_markout_weight + s.tox_shock_weight
        )
        toxicity_score = (
            s.tox_flow_weight * flow_toxicity
            + s.tox_imbalance_weight * abs(size_imbalance)
            + s.tox_markout_weight * min(1.0, negative_markout / max(1.0, s.base_half_spread_ticks))
            + s.tox_shock_weight * shock_score
        ) / total_toxicity_weight
        self.toxicity = max(0.0, min(1.0, toxicity_score))
        if self.ablation == "no_toxicity":
            self.toxicity = 0.0
        if self.ablation != "no_pull" and (jump or self.toxicity >= s.max_toxicity):
            self.halted_until = max(self.halted_until, self.event_count + s.cooldown_events)
        if self.event_count < self.halted_until:
            quote = Quote(None, None, 0, 0, "toxicity_cooldown" if not jump else "volatility_jump")
            self.last_quote = quote
            return quote

        # GLFT closed-form target with configured prior A/k and volatility in ticks/event.
        bid_intensity = self.intensity.estimate("buy")
        ask_intensity = self.intensity.estimate("sell")
        k = (bid_intensity.k + ask_intensity.k) / 2
        a = (bid_intensity.a + ask_intensity.a) / 2
        coef = coefficients(s.gamma, 1.0, max(0.05, k), max(0.01, a))
        inventory_term = (
            0.0
            if self.ablation == "no_inventory_skew"
            else s.inventory_skew_ticks_per_lot * self.inventory
        )
        skew = max(
            -s.max_inventory_skew_ticks,
            min(s.max_inventory_skew_ticks, coef.c2 * sigma + inventory_term),
        )
        half = coef.c1 + 0.5 * coef.c2 * sigma
        required_edge = s.min_edge_ticks + max(0, self.config.exchange.maker_fee_ticks)
        half = max(required_edge, half) * (
            1.0 if self.ablation == "no_widen" else 1.0 + s.tox_spread_multiplier * self.toxicity
        )
        directional_flow = flow_score + ofi
        protection = (
            self.toxicity * max(1.0, s.base_half_spread_ticks) * s.toxicity_side_protection_scale
        )
        bid_protection = max(0.0, -directional_flow) * protection
        ask_protection = max(0.0, directional_flow) * protection
        jitter = self.rng.randint(-s.jitter_ticks, s.jitter_ticks) if s.jitter_ticks else 0
        bid = math.floor(fv - skew - half - bid_protection) + jitter
        ask = math.ceil(fv - skew + half + ask_protection) + jitter
        # The fee-aware floor applies to the final fair-value edge after skew,
        # protection, and jitter. Negative maker fees cannot erode min_edge.
        bid = min(bid, math.floor(fv - required_edge))
        ask = max(ask, math.ceil(fv + required_edge))
        mid = (
            (book.best_bid + book.best_ask) // 2
            if book.best_bid is not None and book.best_ask is not None
            else round(fv)
        )
        band = self.config.exchange.price_band_ticks
        bid = max(1, mid - band, bid)
        ask = min(mid + band, ask)
        if bid >= ask:
            bid, ask = min(bid, ask - 1), max(ask, bid + 1)
        nominal_size = round(
            min(s.max_quote_size, self.config.exchange.max_order_size)
            * (1.0 if self.ablation == "no_size" else 1.0 - s.tox_size_reduction * self.toxicity)
        )
        bid_capacity = max(0, self.config.exchange.position_limit - self.inventory)
        ask_capacity = max(0, self.config.exchange.position_limit + self.inventory)
        max_notional = self.config.exchange.max_notional_ticks_lots
        while bid_capacity and abs(self.inventory + bid_capacity) * bid > max_notional:
            bid_capacity -= 1
        while ask_capacity and abs(self.inventory - ask_capacity) * ask > max_notional:
            ask_capacity -= 1
        min_size = self.config.exchange.min_order_size
        bid_size = (
            min(nominal_size, bid_capacity)
            if self.risk.can_quote("buy", self.inventory, self.pnl_ticks_lots)
            and fv - bid >= required_edge
            else 0
        )
        ask_size = (
            min(nominal_size, ask_capacity)
            if self.risk.can_quote("sell", self.inventory, self.pnl_ticks_lots)
            and ask - fv >= required_edge
            else 0
        )
        bid_size = bid_size if bid_size >= min_size else 0
        ask_size = ask_size if ask_size >= min_size else 0
        quote = Quote(
            bid if bid_size else None,
            ask if ask_size else None,
            bid_size,
            ask_size,
            "halted" if self.risk.halted else "normal",
        )
        stale = self.last_quote_fair is not None and abs(fv - self.last_quote_fair) >= s.stale_ticks
        if stale:
            quote = Quote(quote.bid, quote.ask, quote.bid_size, quote.ask_size, "stale_requote")
        while (
            self.message_events
            and self.event_count - self.message_events[0] >= self.config.exchange.interval_events
        ):
            self.message_events.popleft()
        quote_changed = self.last_quote is None or (
            quote.bid,
            quote.ask,
            quote.bid_size,
            quote.ask_size,
        ) != (
            self.last_quote.bid,
            self.last_quote.ask,
            self.last_quote.bid_size,
            self.last_quote.ask_size,
        )
        if (
            quote_changed
            and len(self.message_events) >= self.config.exchange.max_messages_per_interval
            and not self.risk.halted
        ):
            return self.last_quote or Quote(None, None, 0, 0, "rate_limited")
        if quote_changed:
            self.message_events.append(self.event_count)
        self.last_quote_fair = fv
        self.last_quote = quote
        return quote
