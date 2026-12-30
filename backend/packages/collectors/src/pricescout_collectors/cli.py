"""List collectors or emit offers as JSON Lines, without running PriceScout."""

import argparse
import json
from contextlib import ExitStack
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from . import HtmlOffers, Selection
from .plugins import cache_for, registry, validate
from .policy import read_policy
from .project import ProjectCollector


def tag(value: str) -> str:
    if not value.strip():
        raise argparse.ArgumentTypeError("A filter cannot be empty")
    return value.strip().casefold()


def main():
    parser = argparse.ArgumentParser(prog="pricescout", description=__doc__)
    parser.add_argument("--policy", type=Path, help="Local collectors.toml")
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("collectors", help="List registered collectors")
    collect = commands.add_parser(
        "collect", help="Read a fixture, local cache or live source"
    )
    for command in (listing, collect):
        for field in ("market", "retailer", "provider", "channel", "capability"):
            command.add_argument("--" + field, type=tag)
        command.add_argument(
            "--domain",
            action="append",
            type=tag,
            help="Repeat to include multiple domains",
        )
    listing.add_argument(
        "--sync",
        action="store_true",
        help="Allow uv to download locked collector dependencies",
    )
    listing.add_argument(
        "--json", action="store_true", help="Print the coverage matrix as JSON"
    )
    collect.add_argument("source", nargs="?")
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
    selection = Selection(
        market=args.market,
        retailer=args.retailer,
        provider=args.provider,
        domains=tuple(args.domain or ()),
        channel=args.channel,
        capability=args.capability,
    )
    try:
        sources = selection.sources(
            registry(
                rules=read_policy(args.policy) if args.policy else {},
                offline=not (
                    getattr(args, "live", None) or getattr(args, "sync", False)
                ),
            ).values()
        )
    except ValueError as exc:
        parser.error(str(exc))
    if args.command == "collectors":
        matrix = [
            {
                "id": c.id,
                "label": c.label,
                "market": c.market,
                "retailer": c.retailer,
                "provider": c.provider,
                "domains": c.domains,
                "channels": c.channels,
                "capabilities": c.capabilities,
            }
            for c in sorted(sources, key=lambda c: c.id)
        ]
        if args.json:
            print(json.dumps(matrix, ensure_ascii=False))
        else:
            for meta in matrix:
                print(
                    *(
                        f"{k}={','.join(v) if isinstance(v, tuple) else v}"
                        for k, v in meta.items()
                    ),
                    sep="\t",
                )
        return
    if args.source:
        sources = [c for c in sources if c.id == args.source]
    elif selection == Selection():
        parser.error("Choose a collector or a filter such as --market dk")
    if not sources:
        parser.error("No collectors match these filters")
    if bool(args.fixture) != bool(args.day):
        parser.error("--fixture and --day must be used together")
    if args.fixture and len(sources) != 1:
        parser.error("Select exactly one collector for a fixture")
    found = False
    with ExitStack() as stack:
        client = (
            stack.enter_context(httpx.Client(timeout=60, follow_redirects=True))
            if args.live
            else None
        )
        for source in sources:
            day = datetime.now(ZoneInfo(source.timezone)).date()
            try:
                if args.fixture:
                    if not isinstance(source, (HtmlOffers, ProjectCollector)):
                        parser.error("This source does not support HTML fixtures")
                    rows = source.parse(
                        args.fixture.read_text(encoding="utf-8"), args.day
                    )
                elif client is not None:
                    cache = cache_for(source, args.live)
                    cache.mkdir(parents=True, exist_ok=True)
                    rows = source.collect(client, cache, day)
                else:
                    rows = source.cached(cache_for(source, args.cached), day)
                validate(source, rows, args.day or day)
            except (
                httpx.HTTPError,
                OSError,
                ValueError,
                TypeError,
                KeyError,
                IndexError,
            ) as error:
                parser.error(f"{source.id}: {error}")
            for offer in rows:
                if selection.accepts(offer):
                    found = True
                    print(json.dumps(asdict(offer), ensure_ascii=False, default=str))
    if not found:
        parser.error("No usable offers match these filters")
