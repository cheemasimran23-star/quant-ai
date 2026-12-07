import sqlite3
from contextlib import closing
from pathlib import Path
from ..models import Signal, OrderRequest, Fill

class Ledger:
    def __init__(self, database_path: str):
        path = Path(database_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS signals (
          signal_id TEXT PRIMARY KEY, created_at TEXT, strategy TEXT, venue TEXT,
          instrument TEXT, side TEXT, confidence REAL, expected_edge REAL, rationale TEXT);
        CREATE TABLE IF NOT EXISTS orders (
          order_id TEXT PRIMARY KEY, created_at TEXT, venue TEXT, instrument TEXT,
          side TEXT, quantity REAL, limit_price REAL, strategy TEXT, reduce_only INTEGER);
        CREATE TABLE IF NOT EXISTS fills (
          fill_id TEXT PRIMARY KEY, order_id TEXT, timestamp TEXT, instrument TEXT,
          side TEXT, quantity REAL, price REAL, fee REAL);
        ''')
        self.db.commit()

    def record_signal(self, x: Signal):
        self.db.execute("INSERT OR REPLACE INTO signals VALUES (?,?,?,?,?,?,?,?,?)",
          (x.signal_id, x.created_at.isoformat(), x.strategy, x.venue.value,
           x.instrument, x.side.value, x.confidence, x.expected_edge, x.rationale))
        self.db.commit()

    def record_order(self, x: OrderRequest):
        self.db.execute("INSERT OR REPLACE INTO orders VALUES (?,?,?,?,?,?,?,?,?)",
          (x.order_id, x.created_at.isoformat(), x.venue.value, x.instrument,
           x.side.value, x.quantity, x.limit_price, x.strategy, int(x.reduce_only)))
        self.db.commit()

    def record_fill(self, x: Fill):
        self.db.execute("INSERT OR REPLACE INTO fills VALUES (?,?,?,?,?,?,?,?)",
          (x.fill_id, x.order_id, x.timestamp.isoformat(), x.instrument,
           x.side.value, x.quantity, x.price, x.fee))
        self.db.commit()

    def counts(self):
        with closing(sqlite3.connect(self.path)) as db:
            return {table: db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                    for table in ("signals", "orders", "fills")}
