import asyncio
import json

import pytest

from quantdesk.market import backfill, feed
from quantdesk.market.features import features, snapshot
from quantdesk.market.replay import events, run
from quantdesk.market.store import MarketStore


def candle(open_ms, received, close=100, **source):
    return next(feed.normalize({"channel": "candle", "data": {
        "s": "BTC", "i": "1m", "t": open_ms, "T": open_ms + 59999,
        "o": close, "c": close, "h": close + 1, "l": close - 1, "v": "2", "n": 3,
    }}, received, **source))


def level(price, size):
    return {"px": str(price), "sz": str(size), "n": 1}


def trade(time, identity=7):
    return {"coin": "BTC", "time": time, "side": "A", "px": "100", "sz": "0.4",
            "tid": identity, "users": ["not persisted", "not persisted"]}


def test_stream_records_all_channels_and_deduplicates_trades(tmp_path):
    class Socket:
        def __init__(self):
            self.sent = []
            self.messages = iter([
                {"channel": "subscriptionResponse", "data": {}},
                {"channel": "trades", "data": [trade(1000), {**trade(1000), "px": "NaN"},
                                              trade(1000), trade(1001)]},
                {"channel": "candle", "data": [
                    {"s": "BTC", "i": "1m", "t": 0, "T": 59999,
                     "o": "100", "c": "101", "h": "102", "l": "99", "v": "2", "n": 2}
                ]},
                {"channel": "bbo", "data": {"coin": "BTC", "time": 1200, "bbo": [None, level(101, 1)]}},
                {"channel": "l2Book", "data": {"coin": "BTC", "time": 1300,
                                              "levels": [[level(99, 3)], [level(101, 1)]]}},
            ])

        async def send(self, data):
            self.sent.append(json.loads(data))

        async def recv(self):
            message = next(self.messages, None)
            if message is None:
                raise ConnectionError("fixture complete")
            return json.dumps(message)

    socket = Socket()
    store = MarketStore(tmp_path / "market.db")
    with pytest.raises(ConnectionError, match="fixture complete"):
        asyncio.run(feed.stream(socket, store))
    assert len(socket.sent) == 21
    assert {m["subscription"]["coin"] for m in socket.sent} == {"BTC", "ETH", "SOL"}
    rows = list(events(store, "BTC", 0, feed.now_ms()))
    assert [r["kind"] for r in rows] == ["trade", "trade", "candle", "quote", "book"]
    assert all(r["received_ms"] >= r["event_ms"] and r["source"] == feed.SOURCE for r in rows)
    assert rows[0]["data"] == {"side": "sell", "price": 100, "size": 0.4}
    assert rows[3]["data"]["bid"] is None
    assert snapshot(store, "BTC", "1m", feed.now_ms())["features"]["book_imbalance_5"] == 0.5


def test_replay_holds_open_bars_and_future_revisions(tmp_path):
    store = MarketStore(tmp_path / "market.db")
    store.append([candle(0, 50000, 99), candle(0, 63000, 101),
                  candle(60000, 63000, 103), candle(0, 140000, 110)])
    assert snapshot(store, "BTC", "1m", 50000)["candles"] == []
    for cutoff, expected in ((61000, [99]), (63000, [101]), (140000, [110, 103])):
        actual = snapshot(store, "BTC", "1m", cutoff)
        assert [r["data"]["close"] for r in actual["candles"]] == expected
    decisions = list(run(store, "BTC", "1m", 0, 140000,
                         lambda s: [r["data"]["close"] for r in s["candles"]]))
    assert [(d["as_of_ms"], d["decision"]) for d in decisions] == [
        (50000, []), (63000, [101]), (140000, [110, 103])]
    assert all(d["validation"] == "unvalidated" for d in decisions)


def test_imported_history_uses_receipt_and_clock_rollback_is_monotonic(tmp_path):
    store = MarketStore(tmp_path / "market.db")
    store.append([candle(0, 200000, source="rest", source_channel="candleSnapshot")])
    store.append([candle(60000, 199999)])
    assert snapshot(store, "BTC", "1m", 199999)["candles"] == []
    first, second = list(events(store, "BTC", 0, 200000))
    assert first["channel"] == "candleSnapshot"
    assert second["received_ms"] == 199999 and second["available_ms"] == 200000
    assert store.replay("BTC", 0, 200000, 1, (200000, first["id"])) == [second]


def test_feature_values_and_warmup():
    bars = [{"data": {"close": 100, "high": 101, "low": 99, "volume": 2}}] * 21
    empty = features([], None)
    assert all(value is None for value in empty.values())
    assert features(bars[:13], None)["atr_14"] is None
    assert features(bars, None) == {
        "rsi_14": 50, "ema_20": 100, "atr_14": 2, "candle_vwap_20": 100,
        "momentum_10": 0, "volatility_20": 0, "volume": 2, "book_imbalance_5": None,
    }


def test_backfill_excludes_active_bar_and_retains_source(monkeypatch, tmp_path):
    from io import BytesIO

    current = 90000
    def response(request, timeout):
        req = json.loads(request.data)["req"]
        return BytesIO(json.dumps([
            {"s": req["coin"], "i": req["interval"], "t": t, "T": t + 59999,
             "o": "100", "c": "100", "h": "101", "l": "99", "v": "2", "n": 2}
            for t in (0, 60000)
        ]).encode())

    monkeypatch.setattr(backfill, "now_ms", lambda: current)
    monkeypatch.setattr(backfill, "urlopen", response)
    store = MarketStore(tmp_path / "market.db")
    assert backfill.backfill(store) == 12
    rows = list(events(store, "BTC", 0, current))
    assert len(rows) == 4
    assert all(r["event_ms"] == 0 and r["available_ms"] == current and
               r["source"].endswith(":rest") for r in rows)


def test_api_dashboard_status_and_paginated_replay(monkeypatch, tmp_path):
    import importlib
    from fastapi.testclient import TestClient
    from quantdesk.config import settings

    monkeypatch.setattr(settings, "database_path", str(tmp_path / "market.db"))
    api = importlib.import_module("quantdesk.api.main")
    api.market.append([candle(0, 63000), candle(60000, 63000)])
    with TestClient(api.app) as client:
        assert client.get("/v1/status").json()["live_execution_enabled"] is False
        for path in ("/", "/market.css", "/market.js"):
            assert client.get(path).status_code == 200
        assert "PAPER ONLY" in client.get("/").text
        assert client.get("/v1/market/DOGE/snapshot").status_code == 422
        assert len(client.get("/v1/market/BTC/snapshot", params={"as_of_ms": 63000}).json()["candles"]) == 1
        endpoint = "/v1/market/BTC/replay"
        params = {"start_ms": 0, "end_ms": 63000, "limit": 1}
        first = client.get(endpoint, params=params).json()
        second = client.get(endpoint, params={**params, **first["next_cursor"]}).json()
        assert first["events"][0]["id"] < second["events"][0]["id"]
        assert second["next_cursor"] is None
        assert client.get(endpoint, params={**params, "after_id": 1}).status_code == 422
