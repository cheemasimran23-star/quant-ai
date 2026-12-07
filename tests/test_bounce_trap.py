from quantdesk.strategies.bounce_trap import BounceTrapStrategy
from quantdesk.models import Side

def test_candidate_pattern_emits_research_signal():
    snapshot = {"trend_return": -0.02, "bounce_return": 0.006,
                "resistance_distance": 0.002, "volume_ratio": 0.7,
                "momentum_change": -0.2, "instrument": "BTC-PERP",
                "venue": "hyperliquid"}
    signal = BounceTrapStrategy().evaluate(snapshot)
    assert signal is not None and signal.side == Side.SHORT

def test_incomplete_snapshot_emits_nothing():
    assert BounceTrapStrategy().evaluate({"instrument": "BTC"}) is None
