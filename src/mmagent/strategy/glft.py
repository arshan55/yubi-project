"""GLFT reservation/spread coefficients with stable small-parameter handling."""

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GLFTCoefficients:
    c1: float
    c2: float


def coefficients(gamma: float, delta: float, k: float, intensity: float) -> GLFTCoefficients:
    if min(gamma, delta, k, intensity) <= 0 or not all(
        map(math.isfinite, (gamma, delta, k, intensity))
    ):
        raise ValueError("gamma, delta, k and intensity must be positive and finite")
    x = gamma * delta / k
    c1 = math.log1p(x) / (gamma * delta)
    # Evaluate via logarithms to avoid overflow in the power expression.
    log_c2_sq = math.log(gamma / (2 * intensity * delta * k)) + (
        k / (gamma * delta) + 1
    ) * math.log1p(x)
    return GLFTCoefficients(c1, math.exp(0.5 * min(log_c2_sq, 700.0)))
