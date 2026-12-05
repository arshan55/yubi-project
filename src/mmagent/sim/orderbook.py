"""Small FIFO limit order book with integer quantity accounting."""

from collections import defaultdict, deque
from dataclasses import dataclass

from mmagent.types import BookSnapshot, Level, Side


@dataclass(slots=True)
class RestingOrder:
    order_id: str
    side: Side
    price: int
    remaining: int
    owner: str


class OrderBook:
    def __init__(self) -> None:
        self.bids: dict[int, deque[RestingOrder]] = defaultdict(deque)
        self.asks: dict[int, deque[RestingOrder]] = defaultdict(deque)
        self.sequence = 0

    def _levels(self, side: Side) -> dict[int, deque[RestingOrder]]:
        return self.bids if side is Side.BUY else self.asks

    def place(
        self, side: Side, price: int, quantity: int, owner: str = "agent"
    ) -> list[tuple[RestingOrder, int, int]]:
        if price <= 0 or quantity <= 0:
            return []
        opposite = self._levels(Side.SELL if side is Side.BUY else Side.BUY)
        fills: list[tuple[RestingOrder, int, int]] = []
        while quantity and opposite:
            best = min(opposite) if side is Side.BUY else max(opposite)
            crosses = price >= best if side is Side.BUY else price <= best
            if not crosses:
                break
            queue = opposite[best]
            while quantity and queue:
                resting = queue[0]
                amount = min(quantity, resting.remaining)
                resting.remaining -= amount
                quantity -= amount
                fills.append((resting, amount, best))
                if resting.remaining == 0:
                    queue.popleft()
            if not queue:
                del opposite[best]
        if quantity:
            self.sequence += 1
            self._levels(side)[price].append(
                RestingOrder(str(self.sequence), side, price, quantity, owner)
            )
        return fills

    def cancel(self, order_id: str) -> bool:
        for levels in (self.bids, self.asks):
            for price, queue in list(levels.items()):
                for order in list(queue):
                    if order.order_id == order_id:
                        queue.remove(order)
                        if not queue:
                            del levels[price]
                        return True
        return False

    def snapshot(self, timestamp_ns: int = 0) -> BookSnapshot:
        bids = tuple(
            Level(p, sum(o.remaining for o in q))
            for p, q in sorted(self.bids.items(), reverse=True)
            if q
        )
        asks = tuple(
            Level(p, sum(o.remaining for o in q)) for p, q in sorted(self.asks.items()) if q
        )
        return BookSnapshot(timestamp_ns, bids, asks, self.sequence)

    def assert_uncrossed(self) -> None:
        snap = self.snapshot()
        if (
            snap.best_bid is not None
            and snap.best_ask is not None
            and snap.best_bid >= snap.best_ask
        ):
            raise AssertionError("book is crossed")
