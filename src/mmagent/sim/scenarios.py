"""Synthetic latent-value market regimes."""

import random
from dataclasses import dataclass, field


@dataclass(slots=True)
class PriceProcess:
    seed: int
    initial_mid: int
    regime: str = "quiet"
    mid: int = 0
    latent: float = 0.0
    momentum: int = 0
    event: int = 0
    rng: random.Random = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.mid = self.initial_mid
        self.latent = float(self.initial_mid)
        self.rng = random.Random(self.seed)

    def step(self) -> tuple[int, int]:
        self.event += 1
        if self.regime == "regime_switching":
            sigma = 3 if (self.event // 100) % 2 else 1
        elif self.regime in {"high_vol", "flash_crash"}:
            sigma = 4
        else:
            sigma = 1
        drift = (
            1
            if self.regime == "trending"
            else (-self.momentum if self.regime == "mean_reverting" else 0)
        )
        jump = -20 if self.regime == "flash_crash" and self.event == 50 else 0
        self.latent += self.rng.gauss(drift, sigma) + jump
        new_mid = max(1, round(self.latent))
        self.momentum = max(-10, min(10, new_mid - self.mid))
        self.mid = new_mid
        return self.mid, self.momentum
