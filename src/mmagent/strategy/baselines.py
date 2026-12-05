"""Simple comparison quote policies."""

from mmagent.types import Quote


def fixed_spread(mid: int, half_spread: int = 2, size: int = 1) -> Quote:
    return Quote(mid - half_spread, mid + half_spread, size, size)


def penny_the_best(mid: int, size: int = 1) -> Quote:
    """Stylized one-tick inside quote for the self-play harness."""
    return Quote(mid, mid + 1, size, size)


def aggressive(mid: int, size: int = 3) -> Quote:
    return Quote(mid - 1, mid + 1, size, size)


def avellaneda_stoikov(
    mid: int,
    inventory: int,
    gamma: float = 0.01,
    sigma: float = 1.0,
    horizon: float = 1.0,
    spread: float = 2.0,
) -> Quote:
    reservation = mid - gamma * sigma * sigma * horizon * inventory
    return Quote(int(reservation - spread), int(reservation + spread), 1, 1)
