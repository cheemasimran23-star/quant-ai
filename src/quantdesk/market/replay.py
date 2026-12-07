"""Deterministic walk-forward research. No broker or simulated fills."""
from itertools import groupby

from .features import snapshot


def events(store, symbol, start_ms, end_ms):
    max_id = store.high_watermark()
    cursor = None
    while page := store.replay(symbol, start_ms, end_ms, 500, cursor, max_id=max_id):
        yield from page
        cursor = page[-1]["available_ms"], page[-1]["id"]


def run(store, symbol, interval, start_ms, end_ms, strategy):
    """Yield research decisions from a single chronological pass.

    The callback receives completed-bar state at each distinct availability time.
    Same-millisecond observations form one decision batch. Use a fresh strategy
    instance per run. Any fills, costs and scoring must be modeled separately.
    """
    for cutoff, batch in groupby(events(store, symbol, start_ms, end_ms),
                                key=lambda event: event["available_ms"]):
        latest_id = max(event["id"] for event in batch)
        state = snapshot(store, symbol, interval, cutoff, latest_id)
        decision = strategy(state)
        if decision is not None:
            yield {"as_of_ms": cutoff, "through_id": latest_id,
                   "validation": "unvalidated", "decision": decision}

