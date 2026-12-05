"""Validated YAML configuration."""

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class ExchangeConfig:
    tick_size: int = 1
    lot_size: int = 1
    min_order_size: int = 1
    max_order_size: int = 5
    position_limit: int = 20
    price_band_ticks: int = 10000
    max_notional_ticks_lots: int = 2**63 - 1
    maker_fee_ticks: int = 0
    max_messages_per_interval: int = 20
    interval_events: int = 10
    max_open_orders: int = 10
    counterparty_visible: bool = False
    price_time_priority: bool = True


@dataclass(frozen=True, slots=True)
class StrategyConfig:
    base_half_spread_ticks: float = 2.0
    inventory_skew_ticks_per_lot: float = 0.15
    volatility_spread_scale: float = 0.5
    max_quote_size: int = 3
    min_edge_ticks: int = 1
    ewma_alpha: float = 0.15
    seed: int = 2026
    gamma: float = 0.08
    intensity_a: float = 0.8
    intensity_k: float = 1.2
    max_toxicity: float = 0.92
    stale_ticks: int = 3
    cooldown_events: int = 10
    flow_window: int = 20
    trust_size: int = 2
    max_trust_size: int = 50
    quote_refresh_events: int = 1
    jitter_ticks: int = 0
    volatility_jump_ticks: float = 8.0
    drawdown_limit_ticks: int = 100
    toxicity_side_protection_scale: float = 2.0
    tox_flow_weight: float = 0.45
    tox_imbalance_weight: float = 0.2
    tox_markout_weight: float = 0.15
    tox_shock_weight: float = 0.2
    tox_tradeflow_weight: float = 0.5
    tox_ofi_weight: float = 0.5
    tox_spread_multiplier: float = 2.0
    tox_size_reduction: float = 0.75
    max_inventory_skew_ticks: float = 10.0


@dataclass(frozen=True, slots=True)
class SimulationConfig:
    events: int = 2000
    initial_mid_ticks: int = 10000


@dataclass(frozen=True, slots=True)
class AppConfig:
    exchange: ExchangeConfig = ExchangeConfig()
    strategy: StrategyConfig = StrategyConfig()
    simulation: SimulationConfig = SimulationConfig()

    def validate(self) -> None:
        e, s, sim = self.exchange, self.strategy, self.simulation
        if min(e.tick_size, e.lot_size, e.min_order_size, e.position_limit, e.interval_events) <= 0:
            raise ValueError(
                "tick, lot, minimum size, position limit, and interval must be positive"
            )
        if e.max_order_size < e.min_order_size or s.max_quote_size < e.min_order_size:
            raise ValueError("maximum order/quote size must be at least the minimum")
        if s.min_edge_ticks <= 0 or s.max_quote_size <= 0:
            raise ValueError("minimum edge and quote size must be positive")
        if (
            e.max_messages_per_interval <= 0
            or e.max_open_orders <= 0
            or e.price_band_ticks <= 0
            or e.max_notional_ticks_lots <= 0
        ):
            raise ValueError("message/order limits, notional, and price band must be positive")
        if not 0 < s.ewma_alpha <= 1 or s.base_half_spread_ticks <= 0:
            raise ValueError("EWMA alpha must be in (0, 1] and spread must be positive")
        if (
            min(
                s.gamma,
                s.intensity_a,
                s.intensity_k,
                s.drawdown_limit_ticks,
                s.toxicity_side_protection_scale,
            )
            <= 0
        ):
            raise ValueError("risk aversion and intensity priors must be positive")
        if not 0 <= s.max_toxicity <= 1 or s.flow_window <= 0 or s.cooldown_events < 0:
            raise ValueError(
                "toxicity threshold must be in [0,1], windows positive, cooldown nonnegative"
            )
        if (
            s.max_quote_size > e.max_order_size
            or s.trust_size <= 0
            or s.max_trust_size < s.trust_size
            or s.quote_refresh_events <= 0
        ):
            raise ValueError("quote size, trust size and refresh interval are inconsistent")
        toxicity_weights = (
            s.tox_flow_weight,
            s.tox_imbalance_weight,
            s.tox_markout_weight,
            s.tox_shock_weight,
            s.tox_tradeflow_weight,
            s.tox_ofi_weight,
        )
        if (
            not all(math.isfinite(value) for value in toxicity_weights)
            or not math.isfinite(s.tox_spread_multiplier)
            or not math.isfinite(s.tox_size_reduction)
            or not math.isfinite(s.max_inventory_skew_ticks)
            or any(value < 0 for value in toxicity_weights)
            or s.tox_flow_weight
            + s.tox_imbalance_weight
            + s.tox_markout_weight
            + s.tox_shock_weight
            <= 0
            or s.tox_tradeflow_weight + s.tox_ofi_weight <= 0
            or s.tox_spread_multiplier < 0
            or not 0 <= s.tox_size_reduction <= 1
            or s.max_inventory_skew_ticks <= 0
        ):
            raise ValueError("toxicity weights and defense scales are invalid")
        if sim.events <= 0 or sim.initial_mid_ticks <= 0:
            raise ValueError("simulation events and initial price must be positive")


def load_config(path: str | Path) -> AppConfig:
    # Parse the deliberately simple nested scalar subset used by configs/*.yaml.
    raw: dict[str, Any] = {}
    section: str | None = None
    for line_number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if not line.startswith(" ") and stripped.endswith(":"):
            section = stripped[:-1]
            if section not in {"exchange", "strategy", "simulation"}:
                raise ValueError(f"unknown config section on line {line_number}: {section}")
            raw[section] = {}
            continue
        if section is None or ":" not in stripped:
            raise ValueError(f"unsupported config syntax on line {line_number}")
        key, value = (part.strip() for part in stripped.split(":", 1))
        if not key or not value:
            raise ValueError(f"missing key or scalar value on line {line_number}")
        if value.lower() in {"true", "false"}:
            scalar: Any = value.lower() == "true"
        else:
            try:
                scalar = float(value) if any(ch in value for ch in ".eE") else int(value)
            except ValueError as exc:
                raise ValueError(f"expected scalar on line {line_number}") from exc
        raw[section][key] = scalar
    cfg = AppConfig(
        exchange=ExchangeConfig(**raw.get("exchange", {})),
        strategy=StrategyConfig(**raw.get("strategy", {})),
        simulation=SimulationConfig(**raw.get("simulation", {})),
    )
    cfg.validate()
    return cfg
