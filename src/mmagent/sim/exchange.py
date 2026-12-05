"""Event-driven stylized exchange and exact integer ledger."""

from dataclasses import dataclass, field

from mmagent.sim.orderbook import OrderBook
from mmagent.types import Fill, Side


@dataclass(slots=True)
class Ledger:
    cash_ticks_lots: int = 0
    inventory: int = 0
    seen_fill_ids: set[str] = field(default_factory=set)

    def apply(self, fill: Fill) -> bool:
        if fill.fill_id in self.seen_fill_ids:
            return False
        if fill.quantity <= 0 or fill.price <= 0:
            raise ValueError("fill quantity and price must be positive")
        sign = fill.side.sign
        self.inventory += sign * fill.quantity
        self.cash_ticks_lots -= sign * fill.price * fill.quantity
        self.cash_ticks_lots -= fill.fee_ticks_lots
        self.seen_fill_ids.add(fill.fill_id)
        return True


@dataclass(slots=True)
class Exchange:
    book: OrderBook = field(default_factory=OrderBook)
    timestamp_ns: int = 0
    ledger: Ledger = field(default_factory=Ledger)

    def touch(self, mid: int, depth: int = 10) -> None:
        self.book.place(Side.BUY, mid - 1, depth, "market")
        self.book.place(Side.SELL, mid + 1, depth, "market")
