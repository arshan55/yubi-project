"""Hard inventory and drawdown guard."""

from dataclasses import dataclass


@dataclass(slots=True)
class RiskManager:
    position_limit: int
    drawdown_limit: int
    halted: bool = False
    peak_pnl: int = 0

    def can_quote(self, side: str, inventory: int, pnl: int) -> bool:
        self.peak_pnl = max(self.peak_pnl, pnl)
        if self.peak_pnl - pnl >= self.drawdown_limit:
            self.halted = True
        if self.halted:
            return False
        return not (
            (side == "buy" and inventory >= self.position_limit)
            or (side == "sell" and inventory <= -self.position_limit)
        )

    def reset(self, pnl: int, acknowledged: bool = False) -> bool:
        """Explicit operator reset only after drawdown recovers below half the limit."""
        if not acknowledged or self.peak_pnl - pnl >= self.drawdown_limit // 2:
            return False
        self.halted = False
        self.peak_pnl = pnl
        return True
