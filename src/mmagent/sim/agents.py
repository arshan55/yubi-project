"""Seeded, simple counterparties for controlled simulator scenarios."""

import random
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FlowDecision:
    aggressor_buy: bool
    informed: bool
    quantity: int


class Counterparty:
    def __init__(
        self,
        seed: int,
        informed_probability: float = 0.12,
        momentum_probability: float = 0.08,
        sniper_probability: float = 0.02,
    ) -> None:
        self.rng = random.Random(seed)
        self.informed_probability = informed_probability
        self.momentum_probability = momentum_probability
        self.sniper_probability = sniper_probability

    def decide(self, mid: int, fair: int, momentum: int, regime: str) -> FlowDecision:
        if abs(momentum) >= 3 and self.rng.random() < self.sniper_probability:
            return FlowDecision(momentum > 0, True, max(2, abs(momentum)))
        informed = self.rng.random() < self.informed_probability
        if informed:
            buy = fair > mid
        elif self.rng.random() < self.momentum_probability:
            buy = momentum >= 0
        else:
            buy = self.rng.choice((True, False))
        quantity = 1 if self.rng.random() < 0.9 else 3
        if regime == "high_vol":
            quantity += self.rng.randint(0, 2)
        return FlowDecision(buy, informed, quantity)
