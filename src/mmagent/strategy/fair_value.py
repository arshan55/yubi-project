"""Trust-size-filtered touch microprice with finite-value fallbacks."""

import math
from dataclasses import dataclass

from mmagent.types import BookSnapshot


@dataclass(slots=True)
class FairValue:
    alpha: float
    min_trust_size: int = 1
    max_trust_size: int = 10**9
    value: float | None = None
    confidence: float = 0.0
    observation: float | None = None

    def update(self, book: BookSnapshot, last_trade: float | None = None) -> float | None:
        bid, ask = book.best_bid, book.best_ask
        bq = sum(
            x.size
            for x in book.bids
            if x.price == bid
            and bid is not None
            and self.min_trust_size <= x.size <= self.max_trust_size
        )
        aq = sum(
            x.size
            for x in book.asks
            if x.price == ask
            and ask is not None
            and self.min_trust_size <= x.size <= self.max_trust_size
        )
        candidate: float | None = None
        if bid is not None and ask is not None and bid <= ask and (bq + aq) > 0:
            candidate = (ask * bq + bid * aq) / (bq + aq)
        elif last_trade is not None:
            try:
                if math.isfinite(last_trade) and last_trade > 0:
                    candidate = last_trade
            except (OverflowError, TypeError):
                candidate = None
        if candidate is not None and not math.isfinite(candidate):
            candidate = None
        if candidate is None:
            self.observation = None
            self.confidence *= 0.9
            return self.value
        self.observation = candidate
        if self.value is None:
            self.value = candidate
        else:
            self.value += self.alpha * (candidate - self.value)
        self.confidence = min(1.0, self.confidence + 0.2)
        return self.value
