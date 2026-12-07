from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4
from pydantic import BaseModel, Field

def now():
    return datetime.now(timezone.utc)

class Venue(str, Enum):
    POLYMARKET = "polymarket"
    HYPERLIQUID = "hyperliquid"
    SIMULATED = "simulated"

class Side(str, Enum):
    BUY = "buy"
    SELL = "sell"
    LONG = "long"
    SHORT = "short"

class Signal(BaseModel):
    signal_id: str = Field(default_factory=lambda: str(uuid4()))
    strategy: str
    venue: Venue
    instrument: str
    side: Side
    confidence: float = Field(ge=0, le=1)
    expected_edge: float
    rationale: str
    created_at: datetime = Field(default_factory=now)

class OrderRequest(BaseModel):
    order_id: str = Field(default_factory=lambda: str(uuid4()))
    venue: Venue
    instrument: str
    side: Side
    quantity: float = Field(gt=0)
    limit_price: float = Field(gt=0)
    strategy: str
    reduce_only: bool = False
    created_at: datetime = Field(default_factory=now)

    @property
    def notional(self):
        return self.quantity * self.limit_price

class Fill(BaseModel):
    fill_id: str = Field(default_factory=lambda: str(uuid4()))
    order_id: str
    instrument: str
    side: Side
    quantity: float
    price: float
    fee: float
    timestamp: datetime = Field(default_factory=now)

class RiskDecision(BaseModel):
    approved: bool
    reasons: list[str] = Field(default_factory=list)
