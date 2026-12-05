"""Compact benchmark statistics."""

import random
from statistics import mean, pstdev


def summarize(
    values: list[float], seed: int = 8675309, bootstrap_samples: int = 2000
) -> dict[str, float]:
    if not values:
        return {"mean": 0.0, "std": 0.0, "ci95_low": 0.0, "ci95_high": 0.0}
    avg = mean(values)
    rng = random.Random(seed)
    boot = (
        sorted(
            mean([values[rng.randrange(len(values))] for _ in values])
            for _ in range(bootstrap_samples)
        )
        if len(values) > 1
        else [avg]
    )
    low = boot[int(0.025 * (len(boot) - 1))]
    high = boot[int(0.975 * (len(boot) - 1))]
    return {"mean": avg, "std": pstdev(values), "ci95_low": low, "ci95_high": high}
