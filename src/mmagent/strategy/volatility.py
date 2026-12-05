"""Jump-clipped EWMA of price changes, in ticks per event."""

import math
from dataclasses import dataclass


@dataclass(slots=True)
class Volatility:
    alpha: float
    clip_ticks: float = 20.0
    previous: float | None = None
    variance: float = 0.0
    samples: int = 0
    last_was_jump: bool = False

    def update(self, value: float) -> float:
        if not math.isfinite(value):
            return math.sqrt(self.variance)
        if self.previous is not None:
            raw_delta = value - self.previous
            self.last_was_jump = abs(raw_delta) > self.clip_ticks
            delta = max(-self.clip_ticks, min(self.clip_ticks, raw_delta))
            self.variance = (1 - self.alpha) * self.variance + self.alpha * delta * delta
            self.samples += 1
        else:
            self.last_was_jump = False
        self.previous = value
        return math.sqrt(max(0.0, self.variance))
