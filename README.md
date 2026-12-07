# QUANT AI Trading Platform

Milestone 2 adds a Windows-first market intelligence workstation to the paper trading scaffold. The platform reads public Hyperliquid perpetuals data for BTC, ETH and SOL. The Bounce Trap strategy remains an **unvalidated research hypothesis**. The dashboard and replay runner do not submit orders, and the platform has no live execution or private-key integration.

## Windows setup

Install Python 3.11 or newer, extract the ZIP and open PowerShell in the folder containing pyproject.toml. Both the dashboard and collector should start from that same directory and use the same DATABASE_PATH if you override the default.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
```

If the Python launcher is unavailable, use `python` in place of `py -3`. Calling the virtual environment's Python directly works without changing the PowerShell execution policy.

In the first PowerShell window, optionally import recent elapsed candles, then start recording. The import can return fewer than 100 bars per market and interval. Stop the collector with Ctrl+C.

```powershell
.\.venv\Scripts\python.exe -m quantdesk.market backfill
.\.venv\Scripts\python.exe -m quantdesk.market collect
```

In the second PowerShell window, start the dashboard.

```powershell
.\.venv\Scripts\python.exe -m uvicorn quantdesk.api.main:app --host 127.0.0.1 --port 8000
```

Open [the dashboard](http://127.0.0.1:8000/) or [the API docs](http://127.0.0.1:8000/docs). The dashboard refreshes every three seconds in Latest mode. Choose an **As of** time to examine a historical snapshot in your browser's local timezone.

For phone access on a trusted private Wi-Fi network, bind Uvicorn to your Windows PC's private IPv4 address in place of 127.0.0.1. Run `ipconfig` to find that address. If Windows Firewall prompts, allow access on private networks only. Open `http://<PC IPv4 address>:8000/` on the phone. The API has no authentication, so keep it off the public internet.

## Recording and replay

- SQLite defaults to `data/quantdesk.db` and uses WAL. The existing paper ledger tables and new market observation table share the database. Use one collector per database. The recorder appends observations without automatic retention.
- Records identify the symbol, observation type, transport and public feed channel. `event_ms` contains exchange time (bar open for candles). `received_ms` is local UTC receipt time. `available_ms` is the later of event and receipt time, clamped to preserve database order across local clock rollbacks. IDs break same-millisecond ties. Candle versions remain immutable and trade duplicates are ignored by source, asset, exchange time and trade ID.
- The collector reconnects and resubscribes. Disconnects and local outages can leave gaps. The optional REST import warms candle features and cannot reconstruct historical quotes, depth or trades. Imported data enters replay at its actual receipt time.
- An as-of snapshot uses the last known revision of each elapsed candle. A bar becomes eligible at its scheduled close. It can still be revised on later receipt, and the exchange's scheduled close is not a finality signal. A snapshot can include stale data. The API exposes source and timestamps so research can filter by freshness or coverage.
- Features use up to 100 elapsed candles per interval. RSI and ATR use Wilder smoothing, EMA uses a 20-bar period, VWAP is a 20-bar typical-price approximation, momentum is the 10-bar simple return, and volatility is the population standard deviation of 20 log returns without annualization. Volume is the latest elapsed bar's base volume. Imbalance uses the first five bid and ask levels. Insufficient history returns null. Indicator windows count observed candles and can span gaps.

Example PowerShell commands for a replay period you recorded. Times are UTC epoch milliseconds. Set the start and end to your recording window.

```powershell
$endMs = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
$startMs = $endMs - 300000
.\.venv\Scripts\python.exe -m quantdesk.market snapshot BTC $endMs --interval 1m
.\.venv\Scripts\python.exe -m quantdesk.market replay BTC $startMs $endMs
```

The replay CLI emits JSON Lines in availability order. The HTTP replay API pages by `after_ms` and `after_id`. The Python `quantdesk.market.replay.run` runner freezes the input at the start, groups same-millisecond observations and calls a research callback with point-in-time state. Earlier observations can warm the features. Callback decisions are labeled unvalidated. This foundation leaves fills, fees, P&L, risk evaluation and strategy validation to later backtesting work. The original paper broker is a simplified simulator.

[Hyperliquid WebSocket subscriptions](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/websocket/subscriptions) · [Public info endpoint](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/info-endpoint)
