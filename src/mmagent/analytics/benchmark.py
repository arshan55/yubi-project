"""Seeded held-out, intentionally small benchmark harness."""

import math
import random
import statistics
import time
from dataclasses import dataclass, replace

from mmagent.config import AppConfig
from mmagent.sim.agents import Counterparty
from mmagent.sim.exchange import Ledger
from mmagent.sim.orderbook import OrderBook, RestingOrder
from mmagent.sim.scenarios import PriceProcess
from mmagent.strategy.baselines import aggressive, avellaneda_stoikov, fixed_spread, penny_the_best
from mmagent.strategy.maker import MarketMaker
from mmagent.types import BookSnapshot, Fill, Level, Quote, Side


@dataclass(frozen=True, slots=True)
class Result:
    name: str
    pnl: float
    fills: int
    inventory_abs: float
    latency_ns: int
    markout_1: float = 0.0
    adverse_ratio: float = 0.0
    max_drawdown: float = 0.0
    quote_uptime: float = 0.0
    messages: float = 0.0
    markout_5: float = 0.0
    markout_20: float = 0.0
    max_inventory: int = 0
    latency_p50_ns: int = 0
    latency_p95_ns: int = 0
    latency_max_ns: int = 0
    throughput_events_s: float = 0.0
    regime: str = "quiet"
    opponent: str = "mixed"
    seed: int = 0
    sharpe_per_event: float = 0.0
    intensity_a: float = 0.0
    intensity_k: float = 0.0
    intensity_observations: int = 0
    spread_capture_pnl: float = 0.0
    inventory_markout_pnl: float = 0.0
    fees_paid: float = 0.0
    fill_rate: float = 0.0
    inventory_p95: float = 0.0
    pull_events: int = 0


def run_seed(
    config: AppConfig,
    seed: int,
    strategy: str = "full",
    events: int | None = None,
    regime: str = "quiet",
    opponent: str = "mixed",
    trace: list[dict[str, object]] | None = None,
) -> Result:
    rng = random.Random(seed)
    count = events or config.simulation.events
    process = PriceProcess(seed, config.simulation.initial_mid_ticks, regime)
    counterparty = Counterparty(
        seed + 991,
        informed_probability=0.2 if opponent in {"informed", "all"} else 0.0,
        momentum_probability=0.25 if opponent in {"momentum", "all"} else 0.05,
        sniper_probability=0.12 if opponent in {"sniper", "all"} else 0.0,
    )
    mid = config.simulation.initial_mid_ticks
    ledger = Ledger()
    inventory = 0
    cash = 0
    fills = 0
    inv_abs = 0
    inventory_path: list[int] = []
    fill_contributions: list[tuple[int, int, int, int, int]] = []
    total_fees = 0
    pull_events = 0
    pnl_path: list[float] = []
    event_returns: list[float] = []
    fill_markouts: dict[int, list[float]] = {1: [], 5: [], 20: []}
    pending_markouts: list[tuple[int, int, int, int, str]] = []
    max_inventory = 0
    quote_live = 0
    messages = 0
    last_quote_state: tuple[int | None, int | None, int, int] | None = None
    ablation = strategy.removeprefix("full_") if strategy.startswith("full_") else "full"
    maker_config = replace(
        config, strategy=replace(config.strategy, seed=seed ^ config.strategy.seed)
    )
    maker = MarketMaker(maker_config, ablation=ablation)
    latencies: list[int] = []
    for i in range(count):
        mid, momentum = process.step()
        # External touch liquidity has variable size; tiny spoof-like levels are
        # included occasionally so the configured trust-size filter is exercised.
        bid_size = 1 if i % 37 == 0 else rng.randint(3, 15)
        ask_size = 1 if i % 41 == 0 else rng.randint(3, 15)
        bid_levels = [Level(mid - 1, bid_size), Level(mid - 2, rng.randint(3, 15))]
        ask_levels = [Level(mid + 1, ask_size), Level(mid + 2, rng.randint(3, 15))]
        if opponent in {"spoofer", "all"} and i % 11 < 2:
            bid_levels.append(Level(mid - 1, 500))
            ask_levels.append(Level(mid + 1, 500))
        book = BookSnapshot(i, tuple(bid_levels), tuple(ask_levels), i)
        start = time.perf_counter_ns()
        if strategy == "fixed":
            quote = fixed_spread(mid, 2, 1)
        elif strategy == "as":
            quote = avellaneda_stoikov(mid, inventory)
        elif strategy == "glft_raw":
            maker.inventory = inventory
            fv = maker.fair.update(book)
            sigma = maker.volatility.update(
                maker.fair.observation if maker.fair.observation is not None else mid
            )
            quote = _glft_raw(config, mid if fv is None else fv, sigma, inventory)
        elif strategy == "penny":
            quote = penny_the_best(mid)
        elif strategy == "aggressive":
            quote = aggressive(mid)
        elif strategy in {"fixed", "as", "glft_raw", "penny", "aggressive"}:
            raise ValueError(f"strategy branch not implemented: {strategy}")
        else:
            maker.inventory = inventory
            if regime == "flash_crash" and i == 50:
                maker.halted_until = i + config.strategy.cooldown_events
            quote = maker.on_book(book)
        if quote.bid is not None and quote.ask is not None and quote.bid >= quote.ask:
            raise AssertionError("quote crossed or locked")
        if (
            quote.bid_size > config.strategy.max_quote_size
            or quote.ask_size > config.strategy.max_quote_size
        ):
            raise AssertionError("quote quantity exceeds configured size ceiling")
        latencies.append(time.perf_counter_ns() - start)
        quote_state = (quote.bid, quote.ask, quote.bid_size, quote.ask_size)
        if quote_state != last_quote_state:
            messages += 1
            last_quote_state = quote_state
        quote_live += int(quote.bid is not None or quote.ask is not None)
        pull_events += int(quote.reason in {"halted", "toxicity_cooldown", "volatility_jump"})
        decision = counterparty.decide(mid, round(process.latent), momentum, regime)
        aggressor_side = Side.BUY if decision.aggressor_buy else Side.SELL
        if (
            opponent in {"inventory_sniffer", "all"}
            and strategy.startswith("full")
            and inventory != 0
        ):
            aggressor_side = Side.SELL if inventory > 0 else Side.BUY
        if strategy.startswith("full"):
            maker.record_trade(1 if aggressor_side is Side.BUY else -1)
        # One-event FIFO book: public touch liquidity joins before our quotes,
        # then the counterparty sends a marketable limit order. This models
        # price-time priority and partial fills without carrying stale queues
        # through changing synthetic books.
        event_book = OrderBook()
        public_bid_size, public_ask_size = rng.randint(1, 4), rng.randint(1, 4)
        event_book.place(Side.BUY, max(1, mid - 1), public_bid_size, "public")
        event_book.place(Side.SELL, mid + 1, public_ask_size, "public")
        if opponent in {"competing_mms", "all"}:
            event_book.place(Side.BUY, max(1, mid), 2, "competitor")
        if quote.bid is not None and quote.bid_size > 0:
            event_book.place(Side.BUY, quote.bid, quote.bid_size, "agent")
        if quote.ask is not None and quote.ask_size > 0:
            event_book.place(Side.SELL, quote.ask, quote.ask_size, "agent")
        market_limit = 2**31 - 1 if aggressor_side is Side.BUY else 1
        fills_here = event_book.place(
            aggressor_side, market_limit, decision.quantity, "counterparty"
        )
        filled_sides: set[Side] = set()
        for resting, amount, price in fills_here:
            if resting.owner != "agent":
                continue
            cap = (
                max(0, config.exchange.position_limit - inventory)
                if resting.side is Side.BUY
                else max(0, config.exchange.position_limit + inventory)
            )
            qty = min(amount, cap)
            if qty <= 0:
                continue
            inventory += resting.side.sign * qty
            fee = config.exchange.maker_fee_ticks * qty
            ledger.apply(Fill(f"{seed}:{i}:{fills}", resting.side, price, qty, fee))
            inventory, cash = ledger.inventory, ledger.cash_ticks_lots
            fill_contributions.append((resting.side.sign, price, mid, qty, fee))
            total_fees += fee
            fills += 1
            distance = abs(mid - price)
            maker.record_fill(resting.side.value, resting.side.sign * (mid - price))
            for horizon in fill_markouts:
                pending_markouts.append((i, horizon, resting.side.sign, price, resting.side.value))
            maker.intensity.observe(resting.side.value, distance, True)
            filled_sides.add(resting.side)
        for side, quoted_price in ((Side.BUY, quote.bid), (Side.SELL, quote.ask)):
            if quoted_price is not None and side not in filled_sides:
                maker.intensity.observe(side.value, abs(mid - quoted_price), False)
        event_book.assert_uncrossed()
        if abs(inventory) > config.exchange.position_limit:
            raise AssertionError("inventory invariant violated")
        if ledger.inventory != inventory or ledger.cash_ticks_lots != cash:
            raise AssertionError("integer ledger reconciliation failed")
        inv_abs += abs(inventory)
        max_inventory = max(max_inventory, abs(inventory))
        inventory_path.append(abs(inventory))
        maker.pnl_ticks_lots = cash + inventory * mid
        for item in list(pending_markouts):
            born, horizon, sign, fill_price, fill_side = item
            if i - born >= horizon:
                markout = sign * (mid - fill_price)
                fill_markouts[horizon].append(markout)
                maker.record_fill(fill_side, markout)
                pending_markouts.remove(item)
        pnl_path.append(cash + inventory * mid)
        if len(pnl_path) > 1:
            event_returns.append(pnl_path[-1] - pnl_path[-2])
        if trace is not None:
            trace.append(
                {
                    "event": i,
                    "mid": mid,
                    "latent": round(process.latent, 3),
                    "book_bid": book.best_bid,
                    "book_ask": book.best_ask,
                    "inventory": inventory,
                    "fair_value": maker.fair.value,
                    "sigma": maker.sigma_estimate,
                    "intensity_a_bid": maker.intensity.estimate("buy").a,
                    "intensity_k_bid": maker.intensity.estimate("buy").k,
                    "intensity_a_ask": maker.intensity.estimate("sell").a,
                    "intensity_k_ask": maker.intensity.estimate("sell").k,
                    "flow_score": maker.flow_score,
                    "ofi": maker.ofi,
                    "touch_imbalance": maker.touch_imbalance,
                    "markout_ewma": maker.markout_ewma,
                    "depth_shock": maker.depth_shock,
                    "spread_shock": maker.spread_shock,
                    "toxicity": round(maker.toxicity, 4),
                    "regime": regime,
                    "quote_bid": quote.bid,
                    "quote_ask": quote.ask,
                    "quote_size_bid": quote.bid_size,
                    "quote_size_ask": quote.ask_size,
                    "quote_reason": quote.reason,
                    "fills": fills,
                }
            )
    pnl = cash + inventory * mid
    spread_capture = sum(
        sign * (fill_mid - price) * quantity
        for sign, price, fill_mid, quantity, _ in fill_contributions
    )
    inventory_markout_pnl = sum(
        sign * (mid - fill_mid) * quantity for sign, _, fill_mid, quantity, _ in fill_contributions
    )
    if pnl != spread_capture + inventory_markout_pnl - total_fees:
        raise AssertionError("spread/inventory PnL decomposition does not reconcile")
    latencies.sort()
    p99 = latencies[min(len(latencies) - 1, int(0.99 * len(latencies)))]
    peak = pnl_path[0] if pnl_path else 0
    max_dd = 0.0
    for value in pnl_path:
        peak = max(peak, value)
        max_dd = max(max_dd, peak - value)

    def avg(values: list[float]) -> float:
        return statistics.fmean(values) if values else 0.0

    mark5 = fill_markouts[5]
    inv_sorted = sorted(inventory_path)
    inventory_p95 = float(inv_sorted[min(len(inv_sorted) - 1, int(0.95 * len(inv_sorted)))])
    event_vol = statistics.pstdev(event_returns) if event_returns else 0.0
    sharpe = statistics.fmean(event_returns) / event_vol if event_vol > 0 else 0.0
    bid_fit = maker.intensity.estimate("buy")
    return Result(
        strategy,
        float(pnl),
        fills,
        inv_abs / count,
        p99,
        avg(fill_markouts[1]),
        sum(1 for v in mark5 if v < 0) / max(1, len(mark5)),
        max_dd,
        quote_live / count,
        messages / count,
        avg(mark5),
        avg(fill_markouts[20]),
        max_inventory,
        latencies[int(0.50 * (len(latencies) - 1))],
        latencies[int(0.95 * (len(latencies) - 1))],
        latencies[-1],
        1e9 / max(1.0, statistics.fmean(latencies)),
        regime,
        opponent,
        seed,
        sharpe,
        bid_fit.a,
        bid_fit.k,
        bid_fit.observations + maker.intensity.estimate("sell").observations,
        float(spread_capture),
        float(inventory_markout_pnl),
        float(total_fees),
        fills / max(1, messages),
        inventory_p95,
        pull_events,
    )


def _glft_raw(config: AppConfig, mid: float, sigma: float = 0.0, inventory: int = 0) -> Quote:
    from mmagent.strategy.glft import coefficients

    s = config.strategy
    coef = coefficients(s.gamma, 1.0, s.intensity_k, s.intensity_a)
    half = max(s.min_edge_ticks, coef.c1 + 0.5 * coef.c2 * sigma)
    reservation = mid - coef.c2 * sigma * inventory
    return Quote(math.floor(reservation - half), math.ceil(reservation + half), 1, 1)


def run_selfplay_seed(config: AppConfig, seed: int, events: int | None = None) -> dict[str, Result]:
    """Run the five quoting policies together in the same FIFO event books."""
    names = ("fixed", "penny", "as", "full", "aggressive")
    count = events or config.simulation.events
    rng = random.Random(seed)
    process = PriceProcess(seed, config.simulation.initial_mid_ticks, "regime_switching")
    counterparty = Counterparty(
        seed + 404, informed_probability=0.1, momentum_probability=0.1, sniper_probability=0.05
    )
    ledgers = {name: Ledger() for name in names}
    makers = {
        name: MarketMaker(replace(config, strategy=replace(config.strategy, seed=seed + i)))
        for i, name in enumerate(names)
        if name == "full"
    }
    fill_count = dict.fromkeys(names, 0)
    inv_sums = dict.fromkeys(names, 0)
    max_inv = dict.fromkeys(names, 0)
    for event in range(count):
        mid, momentum = process.step()
        public = BookSnapshot(
            event, (Level(mid - 1, rng.randint(1, 3)),), (Level(mid + 1, rng.randint(1, 3)),), event
        )
        book = OrderBook()
        book.place(Side.BUY, mid - 1, public.bids[0].size, "public")
        book.place(Side.SELL, mid + 1, public.asks[0].size, "public")

        def apply_fills(
            fills: list[tuple[RestingOrder, int, int]],
            incoming: str | None = None,
            incoming_side: Side | None = None,
            event_id: int = event,
        ) -> None:
            for resting_obj, quantity, price in fills:
                resting = resting_obj
                if resting.owner in ledgers:
                    ledgers[resting.owner].apply(
                        Fill(
                            f"{seed}:{event_id}:{fill_count[resting.owner]}",
                            resting.side,
                            price,
                            quantity,
                        )
                    )
                    fill_count[resting.owner] += 1
                if incoming is not None and incoming_side is not None and resting.owner != incoming:
                    ledgers[incoming].apply(
                        Fill(
                            f"{seed}:{event_id}:{fill_count[incoming]}",
                            incoming_side,
                            price,
                            quantity,
                        )
                    )
                    fill_count[incoming] += 1

        for name in names:
            inventory = ledgers[name].inventory
            if name == "fixed":
                quote = fixed_spread(mid, 2, 1)
            elif name == "penny":
                quote = penny_the_best(mid, 1)
            elif name == "as":
                quote = avellaneda_stoikov(mid, inventory)
            elif name == "aggressive":
                quote = aggressive(mid, 3)
            else:
                makers[name].inventory = inventory
                makers[name].pnl_ticks_lots = ledgers[name].cash_ticks_lots + inventory * mid
                quote = makers[name].on_book(public)
            bid_cap = max(0, config.exchange.position_limit - inventory)
            ask_cap = max(0, config.exchange.position_limit + inventory)
            if quote.bid is not None and quote.bid_size and bid_cap:
                side = min(quote.bid_size, bid_cap)
                apply_fills(book.place(Side.BUY, quote.bid, side, name), name, Side.BUY)
            if quote.ask is not None and quote.ask_size and ask_cap:
                side = min(quote.ask_size, ask_cap)
                apply_fills(book.place(Side.SELL, quote.ask, side, name), name, Side.SELL)
        decision = counterparty.decide(mid, round(process.latent), momentum, "regime_switching")
        incoming = Side.BUY if decision.aggressor_buy else Side.SELL
        market_price = 2**31 - 1 if incoming is Side.BUY else 1
        fills = book.place(incoming, market_price, decision.quantity, "counterparty")
        apply_fills(fills)
        for name in names:
            inv = ledgers[name].inventory
            if abs(inv) > config.exchange.position_limit:
                raise AssertionError(f"self-play position limit exceeded for {name}")
            inv_sums[name] += abs(inv)
            max_inv[name] = max(max_inv[name], abs(inv))
    results: dict[str, Result] = {}
    for name in names:
        ledger = ledgers[name]
        results[name] = Result(
            name,
            float(ledger.cash_ticks_lots + ledger.inventory * mid),
            fill_count[name],
            inv_sums[name] / count,
            0,
            max_inventory=max_inv[name],
            regime="regime_switching",
            opponent="selfplay",
            seed=seed,
        )
    return results
