"""Rolling per-side exponential fill-intensity estimator."""

import math
from collections import deque
from dataclasses import dataclass


@dataclass(slots=True)
class IntensityEstimate:
    a: float
    k: float
    samples: int
    confidence: float
    observations: int = 0


class IntensityEstimator:
    def __init__(
        self, prior_a: float, prior_k: float, window: int = 128, min_samples: int = 8
    ) -> None:
        self.prior_a = prior_a
        self.prior_k = prior_k
        self.min_samples = min_samples
        self.observations: dict[str, deque[tuple[float, int]]] = {
            "buy": deque(maxlen=window),
            "sell": deque(maxlen=window),
        }

    def observe(self, side: str, distance: float, filled: bool) -> None:
        if side not in self.observations or distance < 0 or not math.isfinite(distance):
            return
        self.observations[side].append((distance, int(filled)))

    def estimate(self, side: str) -> IntensityEstimate:
        rows = list(self.observations.get(side, ()))
        samples = sum(hit for _, hit in rows)
        if samples < self.min_samples or len(rows) < self.min_samples:
            confidence = min(1.0, samples / self.min_samples)
            return IntensityEstimate(self.prior_a, self.prior_k, samples, confidence, len(rows))
        # Binned smoothed hit rates avoid taking log(0); simple regression estimates k.
        grouped: dict[float, list[int]] = {}
        for distance, hit in rows:
            grouped.setdefault(round(distance, 1), []).append(hit)
        points = [
            (d, math.log((sum(hits) + 0.5) / (len(hits) + 1.0)))
            for d, hits in grouped.items()
            if len(hits) >= 2
        ]
        if len(points) < 2:
            return IntensityEstimate(self.prior_a, self.prior_k, samples, 0.25, len(rows))
        xbar = sum(x for x, _ in points) / len(points)
        ybar = sum(y for _, y in points) / len(points)
        denom = sum((x - xbar) ** 2 for x, _ in points)
        if denom <= 1e-9:
            return IntensityEstimate(self.prior_a, self.prior_k, samples, 0.25, len(rows))
        slope = sum((x - xbar) * (y - ybar) for x, y in points) / denom
        k = max(0.05, min(10.0, -slope))
        log_a = ybar + k * xbar
        a = max(0.01, min(1000.0, math.exp(max(-10.0, min(10.0, log_a)))))
        confidence = min(1.0, len(points) / 8.0) * min(1.0, samples / 32.0)
        return IntensityEstimate(a, k, samples, confidence, len(rows))
