from .base import Strategy
from ..models import Signal, Side, Venue

class BounceTrapStrategy(Strategy):
    # Research hypothesis only; thresholds are placeholders, not validated signals.
    name = "bounce_trap_research"

    def evaluate(self, s: dict) -> Signal | None:
        required = {"trend_return", "bounce_return", "resistance_distance",
                    "volume_ratio", "momentum_change", "instrument", "venue"}
        if not required.issubset(s):
            return None
        conditions = (
            s["trend_return"] < -0.01,
            s["bounce_return"] > 0.003,
            s["resistance_distance"] < 0.004,
            s["volume_ratio"] < 0.9,
            s["momentum_change"] < 0,
        )
        if not all(conditions):
            return None
        return Signal(strategy=self.name, venue=Venue(s["venue"]),
                      instrument=s["instrument"], side=Side.SHORT,
                      confidence=0.5, expected_edge=0.0,
                      rationale="candidate failed-bounce pattern; requires validation")
