"""Hypothesis-backed invariant checks (run by `python -m pytest`)."""

from hypothesis import given, settings
from hypothesis import strategies as st

from mmagent.config import AppConfig
from mmagent.sim.orderbook import OrderBook
from mmagent.strategy.maker import MarketMaker
from mmagent.types import BookSnapshot, Level, Side


@settings(max_examples=100, deadline=None)
@given(
    mid=st.integers(min_value=100, max_value=1_000_000),
    bid_size=st.integers(min_value=0, max_value=10_000),
    ask_size=st.integers(min_value=0, max_value=10_000),
    inventory=st.integers(min_value=-20, max_value=20),
)
def test_quote_invariants_for_generated_books(
    mid: int, bid_size: int, ask_size: int, inventory: int
) -> None:
    cfg = AppConfig()
    maker = MarketMaker(cfg)
    maker.inventory = inventory
    book = BookSnapshot(1, (Level(mid - 1, bid_size),), (Level(mid + 1, ask_size),), sequence=1)
    quote = maker.on_book(book)
    if quote.bid is not None and quote.ask is not None:
        assert quote.bid < quote.ask
    assert quote.bid_size in {0, 1, 2, 3}
    assert quote.ask_size in {0, 1, 2, 3}
    assert abs(maker.inventory) <= cfg.exchange.position_limit


@settings(max_examples=100, deadline=None)
@given(
    bid=st.integers(min_value=2, max_value=10_000),
    ask=st.integers(min_value=2, max_value=10_000),
    quantity=st.integers(min_value=1, max_value=100),
)
def test_orderbook_never_leaves_a_crossed_resting_book(bid: int, ask: int, quantity: int) -> None:
    book = OrderBook()
    book.place(Side.BUY, bid, quantity)
    book.place(Side.SELL, ask, quantity)
    book.assert_uncrossed()
