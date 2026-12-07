import argparse
import asyncio
import json
import logging

from ..config import settings
from .feed import INTERVALS, SYMBOLS, collect
from .features import snapshot
from .replay import events
from .store import MarketStore


def main():
    parser = argparse.ArgumentParser(description="QUANT AI paper market intelligence")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("collect")
    commands.add_parser('backfill')
    for name in ("replay", "snapshot"):
        command = commands.add_parser(name)
        command.add_argument("symbol", choices=SYMBOLS)
        command.add_argument("start_ms", type=int)
        if name == "replay":
            command.add_argument("end_ms", type=int)
        else:
            command.add_argument("--interval", choices=INTERVALS, default="1m")
    args = parser.parse_args()
    store = MarketStore(settings.database_path)
    if args.command == "collect":
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
        try:
            asyncio.run(collect(store))
        except KeyboardInterrupt:
            pass
    elif args.command == "backfill":
        from .backfill import backfill

        print(f'Imported {backfill(store)} elapsed candle observations')
    elif args.command == "snapshot":
        print(json.dumps(snapshot(store, args.symbol, args.interval, args.start_ms)))
    else:
        if args.end_ms < args.start_ms:
            parser.error("end_ms must be at least start_ms")
        for event in events(store, args.symbol, args.start_ms, args.end_ms):
            print(json.dumps(event))


if __name__ == "__main__":
    main()

