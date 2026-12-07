from quantdesk.market.feed import Observation
from quantdesk.market.replay import events
from quantdesk.market.store import MarketStore


def test_replay_freezes_input_while_paging(tmp_path):
    store = MarketStore(tmp_path / "market.db")
    store.append([Observation("BTC", "book", t, t, "fixture", "l2Book",
                              {"bids": [], "asks": []}) for t in range(1, 503)])
    cursor = events(store, "BTC", 0, 10_000)
    assert next(cursor)["event_ms"] == 1
    store.append([Observation("BTC", "book", 503, 503, "fixture", "l2Book",
                              {"bids": [], "asks": []})])
    assert [row["event_ms"] for row in cursor] == list(range(2, 503))
