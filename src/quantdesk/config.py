import os
from pydantic import BaseModel

class Settings(BaseModel):
    trading_mode: str = os.getenv("TRADING_MODE", "paper")
    database_path: str = os.getenv("DATABASE_PATH", "./data/quantdesk.db")
    max_order_notional: float = float(os.getenv("MAX_ORDER_NOTIONAL", "100"))
    max_daily_loss: float = float(os.getenv("MAX_DAILY_LOSS", "200"))
    max_open_notional: float = float(os.getenv("MAX_OPEN_NOTIONAL", "500"))

settings = Settings()
if settings.trading_mode != "paper":
    raise RuntimeError("Starter supports paper mode only; live execution is not implemented.")
