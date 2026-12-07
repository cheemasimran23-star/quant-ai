"""Append-only observations and point-in-time SQLite queries."""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS market_events (
    id INTEGER PRIMARY KEY,
    symbol TEXT NOT NULL,
    kind TEXT NOT NULL,
    event_ms INTEGER NOT NULL,
    received_ms INTEGER NOT NULL,
    available_ms INTEGER NOT NULL,
    source TEXT NOT NULL,
    channel TEXT NOT NULL,
    interval TEXT NOT NULL,
    trade_id TEXT,
    data TEXT NOT NULL,
    close_ms INTEGER
);
CREATE UNIQUE INDEX IF NOT EXISTS market_trade_identity
ON market_events(source, symbol, event_ms, trade_id) WHERE trade_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS market_replay ON market_events(symbol, available_ms, id);
CREATE INDEX IF NOT EXISTS market_lookup
ON market_events(symbol, kind, interval, event_ms DESC, available_ms DESC, id DESC);
"""


def decode(row):
    result = dict(row)
    result["data"] = json.loads(result["data"])
    return result


class MarketStore:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def append(self, events):
        with self.connect() as db:
            # Keep availability monotonic per database even after a wall clock rollback.
            db.execute("BEGIN IMMEDIATE")
            last = db.execute(
                "SELECT available_ms FROM market_events ORDER BY id DESC LIMIT 1"
            ).fetchone()
            available = last[0] if last else 0
            rows = []
            for x in events:
                available = max(available, x.received_ms, x.event_ms)
                rows.append((x.symbol, x.kind, x.event_ms, x.received_ms, available,
                             x.source, x.channel, x.interval, x.trade_id,
                             json.dumps(x.data, allow_nan=False), x.data.get("close_ms")))
            db.executemany("""
                INSERT INTO market_events(symbol, kind, event_ms, received_ms, available_ms,
                    source, channel, interval, trade_id, data, close_ms)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(source, symbol, event_ms, trade_id) WHERE trade_id IS NOT NULL
                DO NOTHING
            """, rows)

    def high_watermark(self):
        with self.connect() as db:
            return db.execute("SELECT coalesce(max(id), 0) FROM market_events").fetchone()[0]

    def replay(self, symbol, start_ms, end_ms, limit, after=None, *, max_id=2**63 - 1):
        cursor = after or (start_ms, 0)
        with self.connect() as db:
            rows = db.execute("""
                SELECT * FROM market_events WHERE symbol = ? AND available_ms BETWEEN ? AND ?
                AND (available_ms, id) > (?, ?) AND id <= ?
                ORDER BY available_ms, id LIMIT ?
            """, (symbol, start_ms, end_ms, *cursor, max_id, limit)).fetchall()
        return [decode(row) for row in rows]

    def state(self, symbol, interval, cutoff_ms, through_id=2**63 - 1):
        with self.connect() as db:
            db.execute("BEGIN")
            # Pick the last known revision per bar. An open bar may appear in replay,
            # but cannot contribute to indicators before its scheduled close.
            candles = db.execute("""
                SELECT e.* FROM market_events e
                WHERE e.id IN (
                    SELECT (
                        SELECT id FROM market_events r
                        WHERE r.symbol = ? AND r.kind = 'candle' AND r.interval = ?
                        AND r.event_ms = b.event_ms AND (r.available_ms, r.id) <= (?, ?)
                        AND r.close_ms <= ?
                        ORDER BY r.available_ms DESC, r.id DESC LIMIT 1
                    )
                    FROM market_events b
                    WHERE b.symbol = ? AND b.kind = 'candle' AND b.interval = ?
                    AND (b.available_ms, b.id) <= (?, ?) AND b.close_ms <= ?
                    GROUP BY b.event_ms ORDER BY b.event_ms DESC LIMIT 100
                )
                ORDER BY e.event_ms
            """, (symbol, interval, cutoff_ms, through_id, cutoff_ms,
                  symbol, interval, cutoff_ms, through_id, cutoff_ms)).fetchall()
            latest = {}
            for kind in ("quote", "book", "trade"):
                row = db.execute("""
                    SELECT * FROM market_events WHERE symbol = ? AND kind = ? AND interval = ''
                    AND (available_ms, id) <= (?, ?)
                    ORDER BY event_ms DESC, available_ms DESC, id DESC LIMIT 1
                """, (symbol, kind, cutoff_ms, through_id)).fetchone()
                latest[kind] = decode(row) if row else None
        return [decode(row) for row in candles], latest

