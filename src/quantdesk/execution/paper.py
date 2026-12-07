from .base import ExecutionAdapter
from ..models import Fill, OrderRequest

class PaperExecutionAdapter(ExecutionAdapter):
    # Simplified deterministic simulator; not an order-book-aware fill model.
    def __init__(self, fee_rate=0.001, slippage_bps=2.0):
        self.fee_rate = fee_rate
        self.slippage_bps = slippage_bps

    async def submit(self, order: OrderRequest) -> Fill:
        direction = 1 if order.side.value in ("buy", "long") else -1
        price = order.limit_price * (1 + direction * self.slippage_bps / 10000)
        fee = order.quantity * price * self.fee_rate
        return Fill(order_id=order.order_id, instrument=order.instrument,
                    side=order.side, quantity=order.quantity, price=price, fee=fee)
