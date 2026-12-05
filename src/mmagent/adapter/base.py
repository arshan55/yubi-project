"""Minimal transport-independent adapter contract."""

from collections.abc import Sequence
from typing import Protocol

from mmagent.types import Action, MarketEvent


class ExchangeAdapter(Protocol):
    def next_event(self) -> MarketEvent | None: ...
    def send(self, actions: Sequence[Action]) -> None: ...
    def now_ns(self) -> int: ...
