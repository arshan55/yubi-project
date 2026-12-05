"""In-process adapter that publishes snapshots and applies place/cancel actions."""

from collections import deque
from collections.abc import Sequence

from mmagent.sim.exchange import Exchange
from mmagent.types import Action, ActionKind, Fill, MarketEvent


class SimExchangeAdapter:
    def __init__(self, exchange: Exchange) -> None:
        self.exchange = exchange
        self.events: deque[MarketEvent] = deque()
        self.own_order_ids: set[str] = set()
        self.fill_counter = 0

    def now_ns(self) -> int:
        return self.exchange.timestamp_ns

    def publish(self, event: MarketEvent) -> None:
        self.events.append(event)
        self.exchange.timestamp_ns = event.timestamp_ns

    def next_event(self) -> MarketEvent | None:
        return self.events.popleft() if self.events else None

    def send(self, actions: Sequence[Action]) -> None:
        for action in actions:
            if action.kind is ActionKind.CANCEL:
                if action.order_id is not None:
                    self.exchange.book.cancel(action.order_id)
                    self.own_order_ids.discard(action.order_id)
                continue
            if action.kind is ActionKind.REPLACE and action.order_id is not None:
                self.exchange.book.cancel(action.order_id)
                self.own_order_ids.discard(action.order_id)
            if action.kind in {ActionKind.PLACE, ActionKind.REPLACE}:
                if action.side is None or action.price is None or action.quantity <= 0:
                    continue
                fills = self.exchange.book.place(
                    action.side, action.price, action.quantity, "agent"
                )
                for resting, quantity, price in fills:
                    if resting.owner == "agent":
                        self.fill_counter += 1
                        self.exchange.ledger.apply(
                            Fill(str(self.fill_counter), resting.side, price, quantity)
                        )
                if self.exchange.book.sequence:
                    self.own_order_ids.add(str(self.exchange.book.sequence))
