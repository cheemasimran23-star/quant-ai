"""Hyperliquid public perpetuals only."""
import asyncio
import json
import logging
import math
import time
from dataclasses import dataclass

SYMBOLS = ("BTC", "ETH", "SOL")
INTERVALS = ("1m", "5m", "15m", "1h")
URL = "wss://api.hyperliquid.xyz/ws"
SOURCE = "hyperliquid:mainnet:perpetuals:websocket"
LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class Observation:
    symbol: str
    kind: str
    event_ms: int
    received_ms: int
    source: str
    channel: str
    data: dict
    interval: str = ""
    trade_id: str | None = None


def now_ms():
    return time.time_ns() // 1_000_000


def number(value):
    result = float(value)
    if not math.isfinite(result) or result < 0:
        raise ValueError("invalid unsigned market value")
    return result


def level(value):
    if value is None:
        return None
    price = number(value["px"])
    if price == 0:
        raise ValueError("zero price")
    return {"price": price, "size": number(value["sz"]), "orders": int(value["n"])}


def normalize(message, received_ms, *, source=SOURCE, source_channel=None):
    channel = message["channel"]
    if channel not in ("candle", "trades", "bbo", "l2Book"):
        return
    payload = message["data"]
    for row in payload if isinstance(payload, list) else [payload]:
        try:
            observation = normalize_row(channel, row, received_ms, source, source_channel)
            if observation.symbol in SYMBOLS:
                yield observation
        except (TypeError, KeyError, ValueError, OverflowError) as exc:
            LOG.warning("Skipping malformed %s observation: %s", channel, exc)


def normalize_row(channel, row, received_ms, source, source_channel):
    symbol = row["s"] if channel == "candle" else row["coin"]
    interval = ""
    trade_id = None
    if channel == "candle":
        kind, interval = "candle", row["i"]
        event_ms, close_ms = int(row["t"]), int(row["T"]) + 1
        if interval not in INTERVALS or close_ms <= event_ms:
            raise ValueError("invalid candle interval or boundary")
        data = {name: number(row[key]) for name, key in (
            ("open", "o"), ("high", "h"), ("low", "l"), ("close", "c"), ("volume", "v")
        )}
        if not 0 < data["low"] <= min(data["open"], data["close"]) <= max(
            data["open"], data["close"]
        ) <= data["high"]:
            raise ValueError("invalid OHLC")
        data.update(close_ms=close_ms, trades=int(row["n"]))
    else:
        event_ms = int(row["time"])
        if channel == "trades":
            kind, trade_id = "trade", str(int(row["tid"]))
            data = {"side": {"B": "buy", "A": "sell"}[row["side"]],
                    "price": number(row["px"]), "size": number(row["sz"])}
            if not data["price"] or not data["size"]:
                raise ValueError("zero trade price or size")
        elif channel == "bbo":
            kind = "quote"
            bid, ask = row["bbo"]
            data = {"bid": level(bid), "ask": level(ask)}
        else:
            kind = "book"
            bids, asks = row["levels"]
            data = {"bids": [level(x) for x in bids if x is not None],
                    "asks": [level(x) for x in asks if x is not None]}
    if event_ms < 0:
        raise ValueError("invalid event timestamp")
    return Observation(symbol, kind, event_ms, received_ms, source, source_channel or channel, data,
                       interval, trade_id)


def subscriptions():
    for symbol in SYMBOLS:
        for channel in ("trades", "bbo", "l2Book"):
            yield {"type": channel, "coin": symbol}
        for interval in INTERVALS:
            yield {"type": "candle", "coin": symbol, "interval": interval}


async def stream(connection, store):
    for subscription in subscriptions():
        await connection.send(json.dumps({"method": "subscribe", "subscription": subscription}))
    while True:
        try:
            raw = await asyncio.wait_for(connection.recv(), 25)
        except TimeoutError:
            await connection.send('{"method":"ping"}')
            raw = await asyncio.wait_for(connection.recv(), 15)
        received = now_ms()
        try:
            message = json.loads(raw)
            if message["channel"] == "error":
                LOG.warning("Hyperliquid subscription error: %s", message.get("data"))
                continue
            events = list(normalize(message, received))
        except (ValueError, TypeError, KeyError):
            LOG.warning("Skipping malformed Hyperliquid message")
            continue
        if events:
            await asyncio.to_thread(store.append, events)


async def collect(store):
    from websockets.asyncio.client import connect
    from websockets.exceptions import WebSocketException

    delay = 1
    while True:
        started = time.monotonic()
        try:
            async with connect(URL, open_timeout=10, close_timeout=3) as socket:
                LOG.info("Connected to %s", URL)
                await stream(socket, store)
        except (OSError, WebSocketException, TimeoutError) as exc:
            if time.monotonic() - started > 60:
                delay = 1
            LOG.warning("Feed disconnected (%s). Retrying in %ss", exc, delay)
            await asyncio.sleep(delay)
            delay = min(30, delay * 2)

