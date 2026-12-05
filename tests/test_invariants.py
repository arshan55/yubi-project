"""Explicit regression checks for the challenge's INV1–INV8 invariants."""

import hashlib
import json
from dataclasses import replace

from mmagent.adapter.sim import SimExchangeAdapter
from mmagent.analytics.benchmark import run_seed
from mmagent.config import AppConfig, ExchangeConfig, SimulationConfig
from mmagent.sim.exchange import Exchange, Ledger
from mmagent.strategy.maker import MarketMaker
from mmagent.strategy.risk import RiskManager
from mmagent.types import Action, ActionKind, BookSnapshot, Fill, Level, Side


def _book(sequence: int, mid: int = 10_000) -> BookSnapshot:
    return BookSnapshot(
        sequence,
        (Level(mid - 1, 10),),
        (Level(mid + 1, 10),),
        sequence=sequence,
    )


def test_inv1_quotes_and_worst_case_fills_stay_within_position_limit() -> None:
    cfg = AppConfig()
    for inventory in (-19, -10, 0, 10, 19):
        maker = MarketMaker(cfg)
        maker.inventory = inventory
        quote = maker.on_book(_book(1))
        assert inventory + quote.bid_size <= cfg.exchange.position_limit
        assert inventory - quote.ask_size >= -cfg.exchange.position_limit
    simulated = run_seed(cfg, 77, events=500, regime="flash_crash", opponent="all")
    assert simulated.max_inventory <= cfg.exchange.position_limit


def test_inv2_quotes_are_never_locked_or_crossed() -> None:
    maker = MarketMaker(AppConfig())
    for seq, mid in enumerate((10_000, 10_001, 10_004, 9_999, 10_003), 1):
        quote = maker.on_book(_book(seq, mid))
        assert quote.bid is None or quote.ask is None or quote.bid < quote.ask


def test_inv3_quote_prices_and_quantities_respect_integer_tick_lot_and_limits() -> None:
    cfg = AppConfig(
        exchange=replace(ExchangeConfig(), max_order_size=3, price_band_ticks=8),
        simulation=SimulationConfig(events=80, initial_mid_ticks=10_000),
    )
    maker = MarketMaker(cfg)
    for seq in range(1, 81):
        book = _book(seq, 10_000 + seq % 3)
        quote = maker.on_book(book)
        for price, size in ((quote.bid, quote.bid_size), (quote.ask, quote.ask_size)):
            if price is not None:
                assert isinstance(price, int) and price > 0
                assert isinstance(size, int)
                assert cfg.exchange.min_order_size <= size <= cfg.exchange.max_order_size
                assert abs(price - 10_000) <= cfg.exchange.price_band_ticks


def test_inv4_seeded_trace_hash_is_repeatable() -> None:
    cfg = AppConfig(simulation=SimulationConfig(events=150, initial_mid_ticks=10_000))
    hashes = []
    for _ in range(2):
        trace: list[dict[str, object]] = []
        run_seed(cfg, 102, events=150, trace=trace)
        encoded = json.dumps(trace, sort_keys=True, separators=(",", ":")).encode()
        hashes.append(hashlib.sha256(encoded).hexdigest())
    assert hashes[0] == hashes[1]


def test_inv5_duplicate_fills_are_idempotent_and_ledger_exact() -> None:
    ledger = Ledger()
    fills = [
        Fill("buy-1", Side.BUY, 101, 2, fee_ticks_lots=1),
        Fill("sell-2", Side.SELL, 105, 1, fee_ticks_lots=-1),
    ]
    assert all(ledger.apply(fill) for fill in fills)
    before = (ledger.cash_ticks_lots, ledger.inventory)
    assert not ledger.apply(fills[0])
    assert (ledger.cash_ticks_lots, ledger.inventory) == before == (-97, 1)


def test_inv6_drawdown_kill_halts_until_explicit_recovery() -> None:
    risk = RiskManager(position_limit=20, drawdown_limit=100)
    assert risk.can_quote("buy", 0, 40)
    assert not risk.can_quote("buy", 0, -60)
    assert risk.halted
    assert not risk.can_quote("sell", 0, 0)
    assert not risk.reset(0, acknowledged=False)
    assert risk.reset(0, acknowledged=True)
    assert not risk.halted

    cfg = AppConfig(
        exchange=replace(ExchangeConfig(), max_messages_per_interval=1),
    )
    maker = MarketMaker(cfg)
    assert maker.on_book(_book(1)).bid is not None
    maker.risk.halted = True
    pulled = maker.on_book(_book(2))
    assert pulled.bid is None and pulled.ask is None and pulled.reason == "halted"


def test_inv7_message_budget_is_enforced_across_changing_quotes() -> None:
    cfg = AppConfig(
        exchange=replace(ExchangeConfig(), max_messages_per_interval=2, interval_events=10)
    )
    maker = MarketMaker(cfg)
    for seq in range(1, 8):
        maker.on_book(_book(seq, 10_000 + seq * 2))
        assert len(maker.message_events) <= cfg.exchange.max_messages_per_interval

    exchange = Exchange()
    adapter = SimExchangeAdapter(
        exchange,
        replace(ExchangeConfig(), max_open_orders=1, max_messages_per_interval=10),
    )
    adapter.send(
        [
            Action(ActionKind.PLACE, Side.BUY, 9_000, 1),
            Action(ActionKind.PLACE, Side.BUY, 8_999, 1),
        ]
    )
    assert len(adapter.own_order_ids) == 1
    assert sum(len(queue) for queue in exchange.book.bids.values()) == 1

    rate_exchange = Exchange()
    rate_adapter = SimExchangeAdapter(
        rate_exchange,
        replace(ExchangeConfig(), max_messages_per_interval=1, interval_events=10),
    )
    rate_adapter.send([Action(ActionKind.PLACE, Side.BUY, 9_000, 1)])
    rate_adapter.send([Action(ActionKind.PLACE, Side.BUY, 8_999, 1)])
    assert len(rate_adapter.message_events) == 1
    assert sum(len(queue) for queue in rate_exchange.book.bids.values()) == 1

    position_exchange = Exchange()
    position_adapter = SimExchangeAdapter(
        position_exchange,
        replace(ExchangeConfig(), position_limit=2, max_open_orders=10),
    )
    position_adapter.send([Action(ActionKind.PLACE, Side.BUY, 9_000, 2)])
    position_adapter.send([Action(ActionKind.PLACE, Side.BUY, 8_999, 1)])
    assert (
        sum(
            order.remaining
            for queue in position_exchange.book.bids.values()
            for order in queue
            if order.order_id in position_adapter.own_order_ids
        )
        == 2
    )


def test_inv8_strategy_latency_percentiles_are_measured_and_ordered() -> None:
    cfg = AppConfig(simulation=SimulationConfig(events=250, initial_mid_ticks=10_000))
    result = run_seed(cfg, 109, events=250)
    assert result.latency_p95_ns > 0
    assert result.latency_ns >= result.latency_p95_ns


def test_rapid_fire_ten_thousand_events_preserves_quote_and_message_limits() -> None:
    cfg = AppConfig()
    maker = MarketMaker(cfg)
    for sequence in range(1, 10_001):
        mid = 10_000 + (sequence % 9) - 4
        quote = maker.on_book(_book(sequence, mid))
        assert quote.bid is None or quote.ask is None or quote.bid < quote.ask
        assert abs(maker.inventory) <= cfg.exchange.position_limit
        assert len(maker.message_events) <= cfg.exchange.max_messages_per_interval
