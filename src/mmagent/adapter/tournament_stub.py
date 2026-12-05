"""Placeholder for the official tournament transport; protocol is not supplied."""

from collections.abc import Sequence

from mmagent.types import Action, MarketEvent


class StubTournamentAdapter:
    """TODO: map official WebSocket/REST messages to events and actions."""

    def next_event(self) -> MarketEvent | None:
        raise NotImplementedError("Implement using the official tournament protocol")

    def send(self, actions: Sequence[Action]) -> None:
        # Example only: websocket.send(json.dumps([encode(a) for a in actions])).
        # Bind this to the official schema, acknowledgement and auth contract.
        raise NotImplementedError("Encode actions according to the official protocol")

    def now_ns(self) -> int:
        raise NotImplementedError("Return exchange time from protocol events")
