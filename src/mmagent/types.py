"""Shared immutable market and order types; monetary values use integer ticks/lots."""

from dataclasses import dataclass
from enum import Enum


class Side(str, Enum):
    BUY = "buy"
    SELL = "sell"

    @property
    def sign(self) -> int:
        return 1 if self is Side.BUY else -1


class ActionKind(str, Enum):
    PLACE = "place"
    CANCEL = "cancel"
    REPLACE = "replace"


@dataclass(frozen=True, slots=True)
class Action:
    kind: ActionKind
    side: Side | None = None
    price: int | None = None
    quantity: int = 0
    order_id: str | None = None


@dataclass(frozen=True, slots=True)
class Order:
    order_id: str
    side: Side
    price: int
    quantity: int
    owner: str


@dataclass(frozen=True, slots=True)
class Trade:
    trade_id: str
    price: int
    quantity: int
    aggressor: Side


@dataclass(frozen=True, slots=True)
class Level:
    price: int
    size: int


@dataclass(frozen=True, slots=True)
class BookSnapshot:
    timestamp_ns: int
    bids: tuple[Level, ...]
    asks: tuple[Level, ...]
    sequence: int = 0

    @property
    def best_bid(self) -> int | None:
        return max((x.price for x in self.bids if x.size > 0 and x.price > 0), default=None)

    @property
    def best_ask(self) -> int | None:
        return min((x.price for x in self.asks if x.size > 0 and x.price > 0), default=None)


@dataclass(frozen=True, slots=True)
class Quote:
    bid: int | None
    ask: int | None
    bid_size: int
    ask_size: int
    reason: str = "normal"


@dataclass(frozen=True, slots=True)
class Fill:
    fill_id: str
    side: Side
    price: int
    quantity: int
    fee_ticks_lots: int = 0


@dataclass(frozen=True, slots=True)
class MarketEvent:
    timestamp_ns: int
    snapshot: BookSnapshot
    sequence: int
    trade: Trade | None = None
