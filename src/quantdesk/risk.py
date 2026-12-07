from dataclasses import dataclass
from .models import OrderRequest, RiskDecision

@dataclass
class RiskLimits:
    max_order_notional: float = 100.0
    max_daily_loss: float = 200.0
    max_open_notional: float = 500.0

class RiskManager:
    def __init__(self, limits: RiskLimits):
        self.limits = limits
        self.daily_realized_pnl = 0.0
        self.open_notional = 0.0
        self.kill_switch = False

    def evaluate(self, order: OrderRequest) -> RiskDecision:
        reasons = []
        if self.kill_switch:
            reasons.append("kill switch is active")
        if order.notional > self.limits.max_order_notional:
            reasons.append("order exceeds maximum notional")
        if self.daily_realized_pnl <= -abs(self.limits.max_daily_loss):
            reasons.append("daily loss limit reached")
        if not order.reduce_only and self.open_notional + order.notional > self.limits.max_open_notional:
            reasons.append("maximum open notional would be exceeded")
        return RiskDecision(approved=not reasons, reasons=reasons)

    def activate_kill_switch(self):
        self.kill_switch = True
