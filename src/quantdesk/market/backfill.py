"""Optional public candle warmup; availability starts at actual receipt."""
import json
from urllib.request import Request, urlopen

from .feed import INTERVALS, SYMBOLS, normalize, now_ms

ENDPOINT = "https://api.hyperliquid.xyz/info"
INTERVAL_MS = {"1m": 60_000, "5m": 300_000, "15m": 900_000, "1h": 3_600_000}


def backfill(store, bars=100):
    total = 0
    for symbol in SYMBOLS:
        for interval in INTERVALS:
            requested = now_ms()
            request = Request(ENDPOINT, json.dumps({
                "type": "candleSnapshot",
                "req": {"coin": symbol, "interval": interval,
                        "startTime": requested - (bars + 1) * INTERVAL_MS[interval],
                        "endTime": requested},
            }).encode(), {"Content-Type": "application/json"})
            with urlopen(request, timeout=15) as response:
                payload = json.load(response)
                received = now_ms()
            events = list(normalize({"channel": "candle", "data": payload}, received,
                                    source="hyperliquid:mainnet:perpetuals:rest",
                                    source_channel="candleSnapshot"))
            closed = [x for x in events if x.symbol == symbol and x.interval == interval
                      and x.data["close_ms"] <= requested]
            store.append(closed[-bars:])
            total += len(closed[-bars:])
    return total
