from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles

from ..config import settings
from ..market.feed import now_ms
from ..market.features import snapshot
from ..market.store import MarketStore
from ..risk import RiskLimits, RiskManager
from ..storage.ledger import Ledger

app = FastAPI(title="QUANT AI Trading Platform", version="0.2.0")
ledger = Ledger(settings.database_path)
market = MarketStore(settings.database_path)
risk = RiskManager(RiskLimits(settings.max_order_notional,
                              settings.max_daily_loss, settings.max_open_notional))
Symbol = Literal["BTC", "ETH", "SOL"]
Interval = Literal["1m", "5m", "15m", "1h"]


@app.get("/health")
def health():
    return {"status": "ok", "mode": settings.trading_mode}


@app.get("/v1/status")
def status():
    return {"platform": "quant-ai-trading-platform", "mode": settings.trading_mode,
            "live_execution_enabled": False, "kill_switch": risk.kill_switch,
            "ledger": ledger.counts()}


@app.post("/v1/risk/kill-switch")
def kill_switch():
    risk.activate_kill_switch()
    return {"kill_switch": True, "message": "New orders blocked by central risk manager"}


@app.get("/v1/market/{symbol}/snapshot")
def market_snapshot(symbol: Symbol, interval: Interval = "1m",
                    as_of_ms: int | None = Query(default=None, ge=0, le=2**63 - 1)):
    return snapshot(market, symbol, interval, now_ms() if as_of_ms is None else as_of_ms)


@app.get("/v1/market/{symbol}/replay")
def market_replay(symbol: Symbol,
                  start_ms: int = Query(ge=0, le=2**63 - 1),
                  end_ms: int = Query(ge=0, le=2**63 - 1),
                  limit: int = Query(default=100, ge=1, le=500),
                  after_ms: int | None = Query(default=None, ge=0, le=2**63 - 1),
                  after_id: int | None = Query(default=None, ge=0, le=2**63 - 1)):
    if end_ms < start_ms or (after_ms is None) != (after_id is None):
        raise HTTPException(422, "Invalid replay range or incomplete cursor")
    after = (after_ms, after_id) if after_ms is not None else None
    rows = market.replay(symbol, start_ms, end_ms, limit + 1, after)
    page = rows[:limit]
    next_cursor = None
    if len(rows) > limit:
        next_cursor = {"after_ms": page[-1]["available_ms"], "after_id": page[-1]["id"]}
    return {"events": page, "next_cursor": next_cursor}


app.mount("/", StaticFiles(directory=Path(__file__).with_name("static"), html=True),
          name="dashboard")

