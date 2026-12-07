"""Indicators evaluated on the latest known version of elapsed candles."""
import math
from statistics import fmean, pstdev


def smoothed(values, period, alpha):
    if len(values) < period:
        return None
    average = fmean(values[:period])
    for value in values[period:]:
        average += alpha * (value - average)
    return average


def features(candles, book):
    bars = [c["data"] for c in candles]
    prices = [b["close"] for b in bars]
    changes = [b - a for a, b in zip(prices, prices[1:])]
    gain = smoothed([max(0, d) for d in changes], 14, 1 / 14)
    loss = smoothed([max(0, -d) for d in changes], 14, 1 / 14)
    rsi = None
    if gain is not None and loss is not None:
        rsi = 100 - 100 / (1 + gain / loss) if loss else (100 if gain else 50)
    ranges = [
        b["high"] - b["low"] if i == 0 else max(
            b["high"] - b["low"], abs(b["high"] - prices[i - 1]),
            abs(b["low"] - prices[i - 1])
        )
        for i, b in enumerate(bars)
    ]
    window = bars[-20:]
    volume = sum(b["volume"] for b in window)
    vwap = sum(
        (b["high"] + b["low"] + b["close"]) / 3 * b["volume"] for b in window
    ) / volume if len(window) == 20 and volume else None
    imbalance = None
    if book:
        bids = sum(level["size"] for level in book["data"]["bids"][:5])
        asks = sum(level["size"] for level in book["data"]["asks"][:5])
        if bids + asks:
            imbalance = (bids - asks) / (bids + asks)
    returns = [math.log(b / a) for a, b in zip(prices[-21:], prices[-20:])] if len(prices) >= 21 else []
    return {
        "rsi_14": rsi,
        "ema_20": smoothed(prices, 20, 2 / 21),
        "atr_14": smoothed(ranges, 14, 1 / 14),
        "candle_vwap_20": vwap,
        "momentum_10": prices[-1] / prices[-11] - 1 if len(prices) >= 11 else None,
        "volatility_20": pstdev(returns) if returns else None,
        "volume": bars[-1]["volume"] if bars else None,
        "book_imbalance_5": imbalance,
    }


def snapshot(store, symbol, interval, cutoff_ms, through_id=2**63 - 1):
    candles, latest = store.state(symbol, interval, cutoff_ms, through_id)
    return {
        "symbol": symbol, "interval": interval, "as_of_ms": cutoff_ms,
        "candles": candles, **latest,
        "features": features(candles, latest["book"]),
    }
