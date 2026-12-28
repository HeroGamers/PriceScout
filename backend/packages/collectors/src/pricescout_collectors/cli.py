"""List collectors or emit offers as JSON Lines, without running PriceScout."""

import argparse
import json
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from . import COLLECTORS, HtmlOffers


def main():
    parser = argparse.ArgumentParser(prog="pricescout", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("collectors", help="List registered collectors")
    collect = commands.add_parser(
        "collect", help="Read a fixture, local cache or live source"
    )
    collect.add_argument("source", choices=sorted(COLLECTORS))
    mode = collect.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--fixture", type=Path, help="Parse saved HTML offline with --day"
    )
    mode.add_argument(
        "--cached", type=Path, help="Read from this cache directory offline"
    )
    mode.add_argument(
        "--live", type=Path, help="Refresh this cache directory if needed"
    )
    collect.add_argument(
        "--day", type=date.fromisoformat, help="Fixture observation date (YYYY-MM-DD)"
    )
    args = parser.parse_args()
    if args.command == "collectors":
        for key, c in sorted(COLLECTORS.items()):
            print(key, c.label, ",".join(c.capabilities), sep="\t")
        return
    if bool(args.fixture) != bool(args.day):
        parser.error("--fixture and --day must be used together")
    source = COLLECTORS[args.source]
    day = datetime.now(ZoneInfo("Europe/Copenhagen")).date()
    try:
        if args.fixture:
            if not isinstance(source, HtmlOffers):
                parser.error("This source does not support HTML fixtures")
            rows = source.parse(args.fixture.read_text(encoding="utf-8"), args.day)
        elif args.cached:
            rows = source.cached(args.cached, day)
        else:
            with httpx.Client(timeout=60, follow_redirects=True) as client:
                rows = source.collect(client, args.live, day)
        if not rows:
            parser.error("No usable offers in cache")
    except (
        httpx.HTTPError,
        OSError,
        ValueError,
        TypeError,
        KeyError,
        IndexError,
    ) as error:
        parser.error(str(error))
    for offer in rows:
        print(json.dumps(asdict(offer), ensure_ascii=False, default=str))
