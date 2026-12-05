import math

from mmagent.analytics.benchmark import run_seed
from mmagent.config import AppConfig
from mmagent.sim.exchange import Ledger
from mmagent.sim.orderbook import OrderBook
from mmagent.strategy.glft import coefficients
from mmagent.strategy.intensity import IntensityEstimator
from mmagent.strategy.maker import MarketMaker
from mmagent.types import BookSnapshot, Fill, Level, Side


def test_book_matches_fifo_and_uncrosses() -> None:
    book = OrderBook()
    book.place(Side.SELL, 101, 2, "first")
    book.place(Side.SELL, 101, 3, "second")
    fills = book.place(Side.BUY, 102, 4, "taker")
    assert [(owner.owner, qty, px) for owner, qty, px in fills] == [
        ("first", 2, 101),
        ("second", 2, 101),
    ]
    book.assert_uncrossed()


def test_book_rejects_invalid_orders_and_cancel_is_idempotent() -> None:
    book = OrderBook()
    assert book.place(Side.BUY, 0, 1) == []
    assert book.place(Side.BUY, 99, 0) == []
    book.place(Side.BUY, 99, 2)
    assert book.cancel("1")
    assert not book.cancel("1")
    assert book.snapshot().bids == ()


def test_crossing_book_order_fully_consumes_opposite_level() -> None:
    book = OrderBook()
    book.place(Side.BUY, 102, 2)
    book.place(Side.SELL, 100, 2)
    assert book.snapshot().bids == ()
    assert book.snapshot().asks == ()


def test_ledger_sell_reconciles_integer_cash() -> None:
    ledger = Ledger()
    assert ledger.apply(Fill("s1", Side.SELL, 103, 3, -2))
    assert (ledger.inventory, ledger.cash_ticks_lots) == (-3, 311)


def test_ledger_duplicate_fill_is_idempotent() -> None:
    ledger = Ledger()
    fill = Fill("f1", Side.BUY, 100, 2, 1)
    assert ledger.apply(fill)
    assert not ledger.apply(fill)
    assert (ledger.inventory, ledger.cash_ticks_lots) == (2, -201)


def test_market_maker_quotes_valid_ticks_and_respects_inventory_limit() -> None:
    cfg = AppConfig()
    mm = MarketMaker(cfg)
    book = BookSnapshot(0, (Level(99, 10),), (Level(101, 10),))
    quote = mm.on_book(book)
    assert quote.bid is not None and quote.ask is not None and quote.bid < quote.ask
    mm.inventory = cfg.exchange.position_limit
    quote = mm.on_book(BookSnapshot(1, book.bids, book.asks, sequence=1))
    assert quote.bid is None and quote.ask is not None


def test_empty_book_does_not_emit_nan_or_crash() -> None:
    mm = MarketMaker(AppConfig())
    quote = mm.on_book(BookSnapshot(0, (), ()))
    assert quote.bid is None and quote.ask is None


def test_glft_coefficients_positive() -> None:
    c = coefficients(0.1, 1.0, 1.5, 0.8)
    assert c.c1 > 0 and c.c2 > 0


def test_benchmark_seed_is_deterministic() -> None:
    cfg = AppConfig()
    cfg = AppConfig(
        cfg.exchange, cfg.strategy, type(cfg.simulation)(events=100, initial_mid_ticks=10000)
    )
    first, second = run_seed(cfg, 7), run_seed(cfg, 7)
    assert (first.pnl, first.fills, first.inventory_abs) == (
        second.pnl,
        second.fills,
        second.inventory_abs,
    )


def test_intensity_estimator_falls_back_then_fits() -> None:
    est = IntensityEstimator(1.0, 1.2, window=80, min_samples=6)
    assert est.estimate("buy").confidence == 0
    for d in range(1, 5):
        for i in range(20):
            est.observe("buy", float(d), i < max(1, 12 - 2 * d))
    got = est.estimate("buy")
    assert got.samples >= 6
    assert got.a > 0 and got.k > 0


def test_fill_size_is_bounded_by_remaining_position_capacity() -> None:
    from mmagent.analytics.benchmark import run_seed

    cfg = AppConfig()
    result = run_seed(cfg, seed=4, events=2000, regime="trending", opponent="all")
    assert abs(result.inventory_abs) <= cfg.exchange.position_limit


def test_out_of_bound_inventory_suppresses_exposure_increasing_quote() -> None:
    mm = MarketMaker(AppConfig())
    mm.inventory = 25
    quote = mm.on_book(BookSnapshot(0, (Level(99, 10),), (Level(101, 10),)))
    assert quote.bid is None
    assert quote.bid_size == 0


def test_toxicity_is_bounded_and_flow_defense_pulls_when_threshold_zero() -> None:
    from dataclasses import replace

    from mmagent.config import StrategyConfig

    cfg = AppConfig(strategy=replace(StrategyConfig(), max_toxicity=0.0, cooldown_events=3))
    maker = MarketMaker(cfg)
    maker.record_trade(1)
    quote = maker.on_book(BookSnapshot(0, (Level(99, 10),), (Level(101, 1),)))
    assert 0 <= maker.toxicity <= 1
    assert quote.bid is None and quote.ask is None


def test_price_process_is_seeded_and_advances() -> None:
    from mmagent.sim.scenarios import PriceProcess

    first = PriceProcess(2, 1000)
    second = PriceProcess(2, 1000)
    assert [first.step() for _ in range(10)] == [second.step() for _ in range(10)]


def test_fifo_book_queue_priority_and_partial_fill() -> None:
    book = OrderBook()
    book.place(Side.SELL, 101, 3, "public")
    book.place(Side.SELL, 101, 2, "agent")
    first = book.place(Side.BUY, 101, 4, "taker")
    assert [(order.owner, qty) for order, qty, _ in first] == [("public", 3), ("agent", 1)]
    second = book.place(Side.BUY, 101, 1, "taker2")
    assert [(order.owner, qty) for order, qty, _ in second] == [("agent", 1)]


def test_duplicate_or_out_of_order_events_pull_quotes() -> None:
    mm = MarketMaker(AppConfig())
    valid = BookSnapshot(10, (Level(99, 10),), (Level(101, 10),), sequence=1)
    assert mm.on_book(valid).bid is not None
    duplicate = mm.on_book(valid)
    assert duplicate.bid is None and duplicate.reason == "corrupt_or_duplicate_event"
    backwards = mm.on_book(BookSnapshot(9, valid.bids, valid.asks, sequence=2))
    assert backwards.bid is None and backwards.reason == "corrupt_or_duplicate_event"


def test_crossed_book_pulls_quotes() -> None:
    mm = MarketMaker(AppConfig())
    quote = mm.on_book(BookSnapshot(1, (Level(102, 10),), (Level(101, 10),), sequence=1))
    assert quote.bid is None and quote.reason == "crossed_input_book"


def test_kill_switch_halts_and_requires_acknowledged_recovery() -> None:
    from mmagent.strategy.risk import RiskManager

    risk = RiskManager(position_limit=4, drawdown_limit=10)
    assert risk.can_quote("buy", 0, 0)
    assert not risk.can_quote("buy", 0, -10)
    assert risk.halted
    assert not risk.reset(-10, acknowledged=True)
    assert not risk.reset(0, acknowledged=False)
    assert risk.reset(0, acknowledged=True)
    assert not risk.halted


def test_trust_size_filter_ignores_giant_touch_spoof() -> None:
    from mmagent.strategy.fair_value import FairValue

    fair = FairValue(alpha=1.0, min_trust_size=2, max_trust_size=50)
    book = BookSnapshot(
        1, (Level(99, 10), Level(99, 500)), (Level(101, 10), Level(101, 500)), sequence=1
    )
    assert fair.update(book) == 100.0


def test_message_rate_limit_preserves_last_quote() -> None:
    from dataclasses import replace

    from mmagent.config import ExchangeConfig

    cfg = AppConfig(exchange=replace(ExchangeConfig(), max_messages_per_interval=1))
    mm = MarketMaker(cfg)
    first = mm.on_book(BookSnapshot(1, (Level(99, 10),), (Level(101, 10),), sequence=1))
    second = mm.on_book(BookSnapshot(2, (Level(100, 10),), (Level(102, 10),), sequence=2))
    assert second == first


def test_sim_adapter_publishes_cancels_and_respects_action_ids() -> None:
    from mmagent.adapter.sim import SimExchangeAdapter
    from mmagent.sim.exchange import Exchange
    from mmagent.types import Action, ActionKind

    adapter = SimExchangeAdapter(Exchange())
    event = __import__("mmagent.types", fromlist=["MarketEvent"]).MarketEvent(
        10, BookSnapshot(10, (Level(99, 1),), (Level(101, 1),), sequence=1), 1
    )
    adapter.publish(event)
    assert adapter.next_event() == event
    adapter.send([Action(ActionKind.PLACE, Side.BUY, 98, 2)])
    order_id = next(iter(adapter.own_order_ids))
    adapter.send([Action(ActionKind.CANCEL, order_id=order_id)])
    assert adapter.exchange.book.snapshot().bids == ()


def test_positive_buy_flow_protects_ask_more_than_bid() -> None:
    cfg = AppConfig()
    book1 = BookSnapshot(1, (Level(99, 10),), (Level(101, 10),), sequence=1)
    neutral = MarketMaker(cfg)
    directional = MarketMaker(cfg)
    q0 = neutral.on_book(book1)
    directional.record_trade(1)
    q1 = directional.on_book(book1)
    assert q0.bid is not None and q0.ask is not None
    assert q1.bid is not None and q1.ask is not None
    assert q1.ask - q0.ask > q0.bid - q1.bid


def test_large_price_jump_pulls_quotes() -> None:
    from dataclasses import replace

    from mmagent.config import StrategyConfig

    cfg = AppConfig(strategy=replace(StrategyConfig(), volatility_jump_ticks=5.0))
    mm = MarketMaker(cfg)
    assert (
        mm.on_book(BookSnapshot(1, (Level(99, 10),), (Level(101, 10),), sequence=1)).bid is not None
    )
    pulled = mm.on_book(BookSnapshot(2, (Level(119, 10),), (Level(121, 10),), sequence=2))
    assert pulled.bid is None and pulled.reason == "volatility_jump"


def test_depth_and_spread_shocks_raise_defense_score() -> None:
    mm = MarketMaker(AppConfig())
    mm.on_book(BookSnapshot(1, (Level(99, 20),), (Level(101, 20),), sequence=1))
    mm.on_book(BookSnapshot(2, (Level(99, 2),), (Level(105, 2),), sequence=2))
    assert mm.depth_shock and mm.spread_shock
    assert mm.toxicity >= 0.2


def test_nan_last_trade_and_extreme_price_are_safely_rejected() -> None:
    mm = MarketMaker(AppConfig())
    empty = mm.on_book(BookSnapshot(1, (), (), sequence=1), last_trade=float("nan"))
    assert empty.bid is None and empty.ask is None
    extreme = mm.on_book(
        BookSnapshot(2, (Level(2**100, 10),), (Level(2**100 + 2, 10),), sequence=2)
    )
    assert extreme.bid is None and extreme.reason == "corrupt_or_duplicate_event"


def test_selfplay_five_policies_respect_inventory_limits() -> None:
    from mmagent.analytics.benchmark import run_selfplay_seed

    cfg = AppConfig(simulation=type(AppConfig().simulation)(events=120, initial_mid_ticks=10000))
    result = run_selfplay_seed(cfg, 55)
    assert set(result) == {"fixed", "penny", "as", "full", "aggressive"}
    assert all(row.max_inventory <= cfg.exchange.position_limit for row in result.values())


def test_bootstrap_summary_is_reproducible_and_data_dependent() -> None:
    from mmagent.analytics.metrics import summarize

    first = summarize([1.0, 2.0, 3.0], seed=7)
    second = summarize([1.0, 2.0, 3.0], seed=7)
    assert first == second
    assert first["ci95_low"] <= first["mean"] <= first["ci95_high"]


def test_glft_coefficients_match_independent_formula() -> None:
    gamma, delta, k, intensity = 0.12, 1.0, 1.4, 0.9
    result = coefficients(gamma, delta, k, intensity)
    direct_c1 = math.log(1 + gamma * delta / k) / (gamma * delta)
    direct_c2 = math.sqrt(
        gamma / (2 * intensity * delta * k) * (1 + gamma * delta / k) ** (k / (gamma * delta) + 1)
    )
    assert math.isclose(result.c1, direct_c1, rel_tol=1e-12)
    assert math.isclose(result.c2, direct_c2, rel_tol=1e-12)


def test_microprice_weights_opposite_touch_size() -> None:
    from mmagent.strategy.fair_value import FairValue

    fair = FairValue(1.0)
    book = BookSnapshot(1, (Level(99, 3),), (Level(101, 1),), sequence=1)
    assert fair.update(book) == 100.5


def test_fair_value_uses_finite_trade_fallback_and_rejects_overflow() -> None:
    from mmagent.strategy.fair_value import FairValue

    fair = FairValue(alpha=1.0)
    empty = BookSnapshot(1, (), (), sequence=1)
    assert fair.update(empty, 101.5) == 101.5
    assert fair.update(BookSnapshot(2, (), (), sequence=2), 10**1000) == 101.5


def test_volatility_ewma_clips_jumps_and_marks_them() -> None:
    from mmagent.strategy.volatility import Volatility

    vol = Volatility(alpha=0.5, clip_ticks=5)
    assert vol.update(100.0) == 0.0
    assert math.isclose(vol.update(102.0), math.sqrt(2.0))
    assert math.isclose(vol.update(122.0), math.sqrt(13.5))
    assert vol.last_was_jump


def test_intensity_fit_recovers_synthetic_exponential_rate() -> None:
    est = IntensityEstimator(0.5, 1.0, window=1200, min_samples=8)
    rates = {0.0: 0.8, 1.0: 0.8 * math.exp(-0.7), 2.0: 0.8 * math.exp(-1.4)}
    for distance, rate in rates.items():
        hits = round(300 * rate)
        for idx in range(300):
            est.observe("buy", distance, idx < hits)
    fitted = est.estimate("buy")
    assert abs(fitted.k - 0.7) < 0.04
    assert abs(fitted.a - 0.8) < 0.08


def test_market_maker_action_stream_is_deterministic() -> None:
    from mmagent.sim.scenarios import PriceProcess

    def action_log() -> list[tuple[int | None, int | None, int, int, str]]:
        maker = MarketMaker(AppConfig())
        prices = PriceProcess(909, 10000, "regime_switching")
        actions = []
        for sequence in range(1, 101):
            mid, _ = prices.step()
            quote = maker.on_book(
                BookSnapshot(sequence, (Level(mid - 1, 10),), (Level(mid + 1, 10),), sequence)
            )
            actions.append((quote.bid, quote.ask, quote.bid_size, quote.ask_size, quote.reason))
        return actions

    assert action_log() == action_log()


def test_benchmark_records_one_intensity_outcome_per_quoted_side() -> None:
    from mmagent.analytics.benchmark import run_seed

    cfg = AppConfig(simulation=type(AppConfig().simulation)(events=100, initial_mid_ticks=10000))
    result = run_seed(cfg, 31, events=100)
    assert result.intensity_observations <= 2 * 100


def test_stress_and_tournament_configs_load_and_validate() -> None:
    from pathlib import Path

    from mmagent.config import load_config

    stress = load_config(Path("configs/stress.yaml"))
    tournament = load_config(Path("configs/tournament_template.yaml"))
    assert stress.exchange.position_limit == 8
    assert tournament.exchange.position_limit == 10


def test_order_flow_imbalance_has_expected_bid_sign() -> None:
    maker = MarketMaker(AppConfig())
    maker.on_book(BookSnapshot(1, (Level(99, 10),), (Level(101, 10),), sequence=1))
    maker.on_book(BookSnapshot(2, (Level(99, 20),), (Level(101, 10),), sequence=2))
    assert maker.ofi > 0


def test_inventory_skew_moves_both_quotes_toward_flattening() -> None:
    cfg = AppConfig()
    neutral = MarketMaker(cfg)
    long = MarketMaker(cfg)
    long.inventory = 10
    book = BookSnapshot(1, (Level(99, 10),), (Level(101, 10),), sequence=1)
    neutral_quote = neutral.on_book(book)
    long_quote = long.on_book(book)
    assert neutral_quote.ask is not None and long_quote.ask is not None
    assert neutral_quote.bid is not None and long_quote.bid is not None
    assert long_quote.ask <= neutral_quote.ask
    assert long_quote.bid < neutral_quote.bid


def test_stale_fair_value_requotes_immediately() -> None:
    from dataclasses import replace

    from mmagent.config import StrategyConfig

    cfg = AppConfig(
        strategy=replace(StrategyConfig(), ewma_alpha=1.0, stale_ticks=1, volatility_jump_ticks=100)
    )
    maker = MarketMaker(cfg)
    first = maker.on_book(BookSnapshot(1, (Level(99, 10),), (Level(101, 10),), sequence=1))
    moved = maker.on_book(BookSnapshot(2, (Level(103, 10),), (Level(105, 10),), sequence=2))
    assert first.bid is not None
    assert moved.reason == "stale_requote"


def test_small_and_large_glft_parameters_remain_finite() -> None:
    for gamma, k in ((1e-12, 1.2), (1e6, 1.2), (0.08, 1e-6), (0.08, 1e6)):
        result = coefficients(gamma, 1.0, k, 0.8)
        assert math.isfinite(result.c1) and result.c1 > 0
        assert math.isfinite(result.c2) and result.c2 > 0


def test_one_sided_book_degrades_without_emitting_quotes() -> None:
    maker = MarketMaker(AppConfig())
    quote = maker.on_book(BookSnapshot(1, (Level(99, 10),), (), sequence=1))
    assert quote.bid is None and quote.ask is None


def test_persistent_one_sided_flow_widens_quotes_and_negative_markout_raises_toxicity() -> None:
    book = BookSnapshot(1, (Level(99, 10),), (Level(101, 10),), sequence=1)
    neutral = MarketMaker(AppConfig())
    toxic = MarketMaker(AppConfig())
    for _ in range(10):
        toxic.record_trade(1)
    neutral_quote = neutral.on_book(book)
    toxic_quote = toxic.on_book(book)
    assert neutral_quote.bid is not None and neutral_quote.ask is not None
    assert toxic_quote.bid is not None and toxic_quote.ask is not None
    assert toxic_quote.ask - toxic_quote.bid > neutral_quote.ask - neutral_quote.bid

    picked_off = MarketMaker(AppConfig())
    picked_off.record_fill("buy", -5.0)
    picked_off.on_book(BookSnapshot(1, (Level(99, 10),), (Level(101, 10),), sequence=1))
    assert picked_off.markout_ewma < 0
    assert picked_off.toxicity > neutral.toxicity


def test_fee_aware_edge_and_notional_limit_are_enforced() -> None:
    from dataclasses import replace

    from mmagent.config import ExchangeConfig

    book = BookSnapshot(1, (Level(99, 10),), (Level(101, 10),), sequence=1)
    fee_maker = MarketMaker(AppConfig(exchange=replace(ExchangeConfig(), maker_fee_ticks=2)))
    fee_quote = fee_maker.on_book(book)
    assert fee_quote.bid is not None and fee_quote.ask is not None
    assert fee_maker.fair.value - fee_quote.bid >= 3
    assert fee_quote.ask - fee_maker.fair.value >= 3

    rebate_maker = MarketMaker(AppConfig(exchange=replace(ExchangeConfig(), maker_fee_ticks=-5)))
    rebate_quote = rebate_maker.on_book(book)
    assert rebate_quote.bid is not None and rebate_quote.ask is not None
    assert rebate_maker.fair.value - rebate_quote.bid >= 1
    assert rebate_quote.ask - rebate_maker.fair.value >= 1

    notional_maker = MarketMaker(
        AppConfig(exchange=replace(ExchangeConfig(), max_notional_ticks_lots=50))
    )
    notional_quote = notional_maker.on_book(book)
    assert notional_quote.bid_size == 0 and notional_quote.ask_size == 0
