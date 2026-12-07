from quantdesk.models import OrderRequest, Side, Venue
from quantdesk.risk import RiskLimits, RiskManager

def order(n=50):
    return OrderRequest(venue=Venue.SIMULATED, instrument="BTC-USD",
                        side=Side.BUY, quantity=n, limit_price=1, strategy="test")

def test_approves_within_limit():
    assert RiskManager(RiskLimits(max_order_notional=100)).evaluate(order()).approved

def test_rejects_over_limit():
    result = RiskManager(RiskLimits(max_order_notional=100)).evaluate(order(101))
    assert not result.approved

def test_kill_switch():
    manager = RiskManager(RiskLimits())
    manager.activate_kill_switch()
    assert not manager.evaluate(order()).approved
