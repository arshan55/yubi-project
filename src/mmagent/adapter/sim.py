"""In-process adapter that publishes snapshots and applies place/cancel actions."""

from collections import deque
from collections.abc import Sequence

from mmagent.config import ExchangeConfig
from mmagent.sim.exchange import Exchange
from mmagent.types import Action, ActionKind, Fill, MarketEvent, Side


class SimExchangeAdapter:
    def __init__(self, exchange: Exchange, config: ExchangeConfig | None = None) -> None:
        self.exchange = exchange
        self.config = config or ExchangeConfig()
        self.events: deque[MarketEvent] = deque()
        self.own_order_ids: set[str] = set()
        self.fill_counter = 0
        self.event_sequence = 0
        self.message_events: deque[int] = deque()

    def now_ns(self) -> int:
        return self.exchange.timestamp_ns

    def publish(self, event: MarketEvent) -> None:
        self.events.append(event)
        self.exchange.timestamp_ns = event.timestamp_ns
        self.event_sequence = event.sequence

    def next_event(self) -> MarketEvent | None:
        return self.events.popleft() if self.events else None

    def send(self, actions: Sequence[Action]) -> None:
        while (
            self.message_events
            and self.event_sequence - self.message_events[0] >= self.config.interval_events
        ):
            self.message_events.popleft()
        if not actions or len(self.message_events) >= self.config.max_messages_per_interval:
            return
        # A sequence of side actions is one atomic transport message/batch.
        self.message_events.append(self.event_sequence)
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
                if (
                    action.side is None
                    or action.price is None
                    or action.quantity < self.config.min_order_size
                    or action.quantity > self.config.max_order_size
                    or action.price <= 0
                    or len(self.own_order_ids) >= self.config.max_open_orders
                ):
                    continue
                inventory = self.exchange.ledger.inventory
                open_buys = 0
                open_sells = 0
                for side_book in (self.exchange.book.bids, self.exchange.book.asks):
                    for queue in side_book.values():
                        for resting in queue:
                            if resting.order_id not in self.own_order_ids:
                                continue
                            if resting.side is Side.BUY:
                                open_buys += resting.remaining
                            else:
                                open_sells += resting.remaining
                if action.side is Side.BUY:
                    open_buys += action.quantity
                else:
                    open_sells += action.quantity
                if (
                    inventory + open_buys > self.config.position_limit
                    or inventory - open_sells < -self.config.position_limit
                ):
                    continue
                prior_sequence = self.exchange.book.sequence
                fills = self.exchange.book.place(
                    action.side, action.price, action.quantity, "agent"
                )
                for resting, quantity, price in fills:
                    if resting.owner == "agent":
                        self.fill_counter += 1
                        self.exchange.ledger.apply(
                            Fill(str(self.fill_counter), resting.side, price, quantity)
                        )
                if self.exchange.book.sequence > prior_sequence:
                    self.own_order_ids.add(str(self.exchange.book.sequence))
