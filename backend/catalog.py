"""Build the local, offline Danish catalogue. Prices in øre."""

import json
import os
import re
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, datetime
from threading import Lock
from zoneinfo import ZoneInfo

import httpx
from pricescout_collectors import COLLECTORS, Offer, Selection
from pricescout_collectors.plugins import cache_for, registry, validate

import checks
import extra
import flyer_history
import ledger
import patterns
import previous
import product_groups
import references
import snapshot
import source_health
import visibility
from paths import DATA
from pricing import active_on, calendar_status, flyer_limits
from products import dagrofa_size, enrich, measure, ore
from sources import (
    archive,
    bilkatogo,
    branches,
    drinks,
    etilbudsavis,
    grocers,
    incito,
    leaflets,
    madpris,
    members,
    nemlig,
    nemlig_codes,
    open_prices,
    pantry,
    print_flyers,
    retail,
    salling_flyers,
    spar,
    supplement,
    tjek,
    webshops,
    weekly,
    wolt,
)
from sources.cache import save
from sources.rema import rema_listing, rema_terms

STORES = {
    "netto": "Netto",
    "fotex": "Føtex",
    "bilkatogo": "BilkaToGo",
    "meny": "MENY",
    "spar": "SPAR",
    "minkobmand": "Min Købmand",
    "rema1000": "REMA 1000",
}


def today():
    return datetime.now(ZoneInfo("Europe/Copenhagen")).date()


def collect_group(attempt, *readers):
    """Keep all readers on one host sequential and reuse the connection."""
    with httpx.Client(timeout=60, follow_redirects=True) as client:
        for tag, fn in readers:
            attempt(tag, fn, client)


def collector_selection(sources=None) -> Selection:
    if sources is None:
        sources = registry(rules=visibility.policy(DATA))
    configured = os.getenv("PRICESCOUT_COLLECTOR_DOMAINS", "groceries")
    domains = tuple(
        dict.fromkeys(d.strip().casefold() for d in configured.split(",") if d.strip())
    )
    supported = {d for c in sources.values() if c.market == "DK" for d in c.domains}
    if not domains or (supported and set(domains) - supported):
        raise ValueError(f"Unknown or empty collector domains: {configured}")
    return Selection(market="DK", domains=domains, capability="offers")


def download(sources=None):
    if sources is None:
        sources = registry(offline=False, rules=visibility.policy(DATA))
    selection = collector_selection(sources)
    direct_stores = tjek.selection(os.getenv("PRICESCOUT_ETILBUDSAVIS", ""))
    DATA.mkdir(exist_ok=True)
    report = {}
    stamp = today().isoformat()
    lock = Lock()
    running = set()
    started = time.monotonic()

    def progress(status="started"):
        save(
            DATA / "collection.json",
            {
                "day": stamp,
                "status": status,
                "attempts": report,
                "running": sorted(running),
                "elapsed_seconds": int(time.monotonic() - started),
            },
        )

    progress()

    def attempt(tag, fn, *args, **kwargs):
        with lock:
            running.add(tag)
            progress()
        result = None
        try:
            result = fn(*args, **kwargs)
            status = "ok"
        except (
            httpx.HTTPError,
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            ArithmeticError,
        ) as error:
            status = type(error).__name__
            print(
                "Keeping prior source",
                tag,
                type(error).__name__,
                str(error)[:150],
                flush=True,
            )
        with lock:
            report[tag] = status
            running.remove(tag)
            progress()
        return result

    def json_get(url):
        return client.get(url).raise_for_status().json()

    def flyers():
        doc = json_get(extra.HVERDAG)
        if not doc["docs"] or not any(
            extra.flyers(doc["docs"], stamp, include_future=True)
        ):
            raise ValueError("No current or future promotions")
        save(DATA / "hverdag.json", doc)

    bilkatogo_skus = set()

    def daglige(key, path):
        feed = json_get(
            f"https://dagligepriser.dk/data/latest-canonical.{key}.compressed.json"
        )
        if feed["n"] < 100 or key not in feed["stores"] or not feed["dates"]:
            raise ValueError("Empty feed")
        if path.exists():
            old = json.loads(path.read_bytes())
            if old["dates"][-1] > feed["dates"][-1] or old["n"] * 0.6 > feed["n"]:
                raise ValueError("Older or substantially incomplete feed")
            del old
        # Consume the complete stream before publishing a new variable-length layout.
        rows = entries(feed, include_missing=key == "nemlig")
        # Reuse the validation pass for the secondary-only stock check.
        if key == "bilkatogo":
            present = {sku for sku, _, _ in rows}
            count = len(present)
        else:
            count = sum(1 for _ in rows)
        if count < 100:
            raise ValueError("Too few usable prices")
        save(path, feed)
        if key == "bilkatogo":
            bilkatogo_skus.update(present)

    def rema():
        rows = []
        expected = None
        for page in range(1, 21):
            if page > 1:
                time.sleep(1.0)
            d = json_get(
                f"https://api.digital.rema1000.dk/api/search/products?query=&page={page}&per_page=1000"
            )
            meta = d["meta"]["pagination"]
            expected = meta["total"]
            rows.extend(d["data"])
            if page == meta["last_page"]:
                break
        if (
            not expected
            or expected < 500
            or len(rows) != expected
            or len({r["id"] for r in rows}) != expected
        ):
            raise ValueError("Incomplete REMA")
        for r in rows:
            if not isinstance(r["prices"], list) or not r["name"] or not r["category"]:
                raise ValueError("Invalid REMA listing")
            for price in r["prices"]:
                rema_terms(price)
        save(DATA / "rema-live.json", rows)

    def product_codes(session):
        nemlig_codes.collect(session, extra.online(stamp), stamp)

    def online_stock():
        feed = DATA / "bilkatogo.json"
        if not feed.exists() or bilkatogo.recent(bilkatogo.STOCK):
            return
        if not bilkatogo_skus:
            bilkatogo_skus.update(
                sku for sku, _, _ in entries(json.loads(feed.read_bytes()))
            )
        skus = supplement.bilkatogo_candidates(stamp, bilkatogo_skus)
        bilkatogo.collect_stock(stamp, skus)

    # These three long shelf passes can wait on their own crawl delays at
    # the same time. Never split the Nemlig origin across jobs. All writers
    # finish before the catalogue reads the cache or publishes a generation.
    with (
        ThreadPoolExecutor(max_workers=3) as pool,
        httpx.Client(timeout=60, follow_redirects=True) as client,
    ):
        jobs = [
            pool.submit(collect_group, attempt, ("sources.wolt.collect", wolt.collect)),
            pool.submit(collect_group, attempt, ("sources.spar.collect", spar.collect)),
            pool.submit(
                collect_group,
                attempt,
                ("extra.collect_nemlig", extra.collect_nemlig),
                ("sources.nemlig.collect_shelves", nemlig.collect_shelves),
                ("nemlig-codes", product_codes),
            ),
        ]
        covered = set()
        if direct_stores:
            covered = (
                attempt("etilbudsavis", tjek.collect, client, direct_stores, stamp)
                or set()
            )
        # Hverdag exports a single file across all five chains.
        if not covered.issuperset(extra.FLYERS.values()):
            attempt("hverdag", flyers)
        attempt("flyer-history", flyer_history.collect, client, stamp, DATA)
        for key in print_flyers.SITES:
            attempt("print-" + key, print_flyers.collect, client, key, stamp)
        for collector in selection.sources(sources.values()):
            cache = cache_for(collector, DATA)
            cache.mkdir(parents=True, exist_ok=True)
            attempt(
                collector.id.removeprefix("dk."),
                collector.collect,
                client,
                cache,
                date.fromisoformat(stamp),
            )
        for key in STORES:
            attempt("daglige-" + key, daglige, key, DATA / f"{key}.json")
            time.sleep(1.5)
        archive_path = DATA / "nemlig-archive.json"
        if (
            not archive_path.exists()
            or archive_path.stat().st_mtime < time.time() - 7 * 86400
        ):
            attempt("nemlig-archive", daglige, "nemlig", archive_path)
        attempt("rema-live", rema)
        attempt("branch-addresses", branches.collect, client, stamp)
        for chain in salling_flyers.SITES:
            attempt("weekly-" + chain, salling_flyers.collect, client, chain, stamp)
        attempt("extra.collect_lidl", extra.collect_lidl, client)
        # These feeds also identify individual variants and special editions.
        # Replacing their weekly downloads trades coverage for fewer requests.
        prefer_direct = os.getenv("PRICESCOUT_PREFER_ETILBUDSAVIS") == "1"
        for fn in (weekly.collect, leaflets.collect):
            attempt(
                fn.__module__ + ".collect",
                fn,
                client,
                skip_stores=covered if prefer_direct else set(),
            )
        for fn in (
            checks.refresh,
            madpris.collect,
            webshops.collect_helsam,
            webshops.collect_motatos,
            grocers.collect_aar,
            grocers.collect_organic,
            retail.collect_bevco,
            retail.collect_jware,
            retail.collect_sartorvet,
            open_prices.collect,
        ):
            attempt(fn.__module__ + "." + fn.__name__, fn, client)
        for shop in pantry.DEPARTMENTS:
            attempt("pantry-" + shop, pantry.collect, client, shop)
        for shop in drinks.PAGES:
            attempt("drinks-" + shop, drinks.collect, client, shop)
        for source in members.URLS:
            attempt(source, members.collect, client, source)
        # Both BilkaToGo passes share a browser cooldown. Check secondary
        # listings only after today's catalogue and Madpris update attempts.
        attempt("bilkatogo-stock", online_stock)
        attempt("bilkatogo-live", bilkatogo.collect, client, stamp)
        for job in jobs:
            job.result()
    progress("complete")


def entries(feed, *, include_missing=False):
    a = feed["data"]
    i = 0
    for _ in range(feed["n"]):
        _, sku, name, _, missing, count = a[i : i + 6]
        i += 6
        end = i + count * 4
        if count and (include_missing or not missing):
            h = [(feed["dates"][a[j]], *a[j + 1 : j + 4]) for j in range(i, end, 4)]
            yield str(sku), name, h
        i = end + 5
    if i != len(a):
        raise ValueError("Unknown format")


def clean(name):
    name = name.replace("&nbsp;", " ")
    name = re.sub(r"<br\s*/?>", " ", name, flags=re.IGNORECASE)
    return " · ".join(
        dict.fromkeys(
            re.sub(
                r"\s+", " ", re.sub(r"\(dp\)|\bfp\b", "", x, flags=re.IGNORECASE)
            ).strip()
            for x in name.split(", ")
        )
    ).strip(" ·/")


def catalogue_offer(offer: Offer) -> dict:
    """Translate a validated observation to the existing DK snapshot format."""
    if offer.currency != "DKK":
        raise ValueError("Unexpected currency for DK")
    row = {
        "id": offer.id,
        "store": offer.store,
        "name": offer.name,
        "sourceDay": offer.observed.isoformat(),
        "price": offer.price,
        "codes": [],
        "qty": 0,
        "unit": "",
        "sale": True,
        "h": [[offer.observed.strftime("%Y%m%d"), offer.price]],
        "link": offer.link,
        "image": offer.image,
    }
    if offer.domain:
        row["domain"] = offer.domain
    if offer.limit is not None:
        row["limit"] = offer.limit
    if offer.ends:
        row["ends"] = offer.ends.isoformat()
    return row


def cached_offers(collector, day, selection):
    stamp = date.fromisoformat(day)
    rows = collector.cached(cache_for(collector, DATA), stamp)
    for offer in validate(collector, rows, stamp):
        if selection.accepts(offer):
            row = catalogue_offer(offer)
            if collector.channels == ("online",):
                row["online"] = True
            yield row


def partition_collectors(sources, selection, rules, day):
    """Read restricted sources separately before any shared enrichment or persistence."""
    selected = []
    restricted = {}
    for collector in selection.sources(sources.values()):
        rule = rules.get(collector.id, {})
        if rule.get("disabled"):
            continue
        if not rule.get("groups"):
            selected.append(collector)
            continue
        rows = list(cached_offers(collector, day, selection))
        for row in rows:
            row["qty"], row["unit"] = measure(row["name"])
        enrich(rows)
        product_groups.assign(rows)
        restricted[collector.id] = {"label": collector.label, "items": rows}
    return selected, restricted


def build(sources=None, rules=None):
    if rules is None:
        rules = visibility.policy(DATA)
    if sources is None:
        sources = registry(rules=rules)
    items: list[dict] = []
    prior = {}
    dates = {}
    for s in STORES:
        path = DATA / f"{s}.json"
        if not path.exists():
            continue
        feed = json.loads(path.read_bytes())
        dates[s] = date.fromisoformat(feed["dates"][-1]).isoformat()
        for sku, raw, h in entries(feed):
            _, price, q, u = h[0]
            if not price or price <= 0:
                continue
            name = clean(raw)
            if not name:
                continue
            qty, unit = measure(name, q, u)
            hist = [
                [day, ore(p)] for day, p, w, t in h if p and p > 0 and w == q and t == u
            ]
            if s == "rema1000":
                prior[sku] = (hist, qty, unit)
                continue
            codes = [sku] if len(sku) == 13 and sku.isdigit() else []
            if sku == "5060337502290":
                name = "Monster Ultra White · 50 cl"
            conflict = sku == "158452" or (
                (q or 0) > 0 and u in ("ml", "g") and not qty
            )
            # A printed volume can describe one drink inside a carton. Keep
            # the catalogue total as evidence pending an independent match.
            reported = {}
            if (
                conflict
                and s in {"fotex", "bilkatogo"}
                and u == "ml"
                and 1000 <= (q or 0) <= 15000
            ):
                reported["reportedPackMl"] = q
            if conflict:
                qty, unit = 0, ""
            elif s in {"meny", "spar", "minkobmand"}:
                qty, unit = dagrofa_size(name, qty, unit)
            items.append(
                {
                    "id": s + "-" + sku,
                    **reported,
                    **({"sizeConflict": True} if conflict else {}),
                    "store": s,
                    "sourceDay": dates[s],
                    "name": name,
                    "price": ore(price),
                    "qty": qty,
                    "unit": unit,
                    "codes": codes,
                    "h": hist,
                }
            )
        del feed
    live = DATA / "rema-live.json"
    day = extra.source_day(live) if live.exists() else today().isoformat()
    if live.exists():
        dates["rema1000"] = day
    for i in json.loads(live.read_bytes()) if live.exists() else []:
        if row := rema_listing(i, day, prior):
            items.append(row)
    day = today().isoformat()
    chains = {k: v for k, v in STORES.items() if k in dates}
    items = [active_on(i, day) if i.get("future") else i for i in items]
    items = [i for i in items if calendar_status(i, day) == "current"]
    selection = collector_selection(sources)
    selected, restricted = partition_collectors(sources, selection, rules, day)
    for collector in selected:
        if collector.id in COLLECTORS:
            for row in cached_offers(collector, day, selection):
                chains[row["store"]] = collector.label
                dates[row["store"]] = row["sourceDay"]
                items.append(row)
    sold_out = {}
    for k, label, more in [
        ("lidl", "Lidl", extra.lidl(day)),
        ("nemlig", "Nemlig", extra.online(day, sold_out=sold_out)),
    ]:
        if not more:
            continue
        dates[k] = max(row["sourceDay"] for row in more)
        chains[k] = label
        for row in more:
            if not row.get("weightBasis"):
                row["qty"], row["unit"] = measure(row["name"])
            row["h"] = [[row["sourceDay"].replace("-", ""), row["price"]]]
            items.append(row)
    for row in items:
        if (
            row.get("link")
            and row["store"] != "rema1000"
            and row.get("sale")
            and not row.get("weightBasis")
            and not re.search(r"\d[-–]\d", row["name"])
        ):
            row["qty"], row["unit"] = measure(row["name"])
    upcoming = []
    direct = tjek.cached(day)
    flyers = DATA / "hverdag.json"
    if flyers.exists():
        for offer in extra.flyers(
            json.loads(flyers.read_bytes())["docs"],
            day,
            include_future=True,
            windows=print_flyers.windows(),
            skip_editions=direct,
        ):
            if offer["store"] == "bilka":
                chains["bilka"] = "Bilka"
                dates["bilka"] = offer["sourceDay"]
            (upcoming if offer["starts"] > day else items).append(offer)
    for label, row in weekly.offers(day):
        key = row["store"]
        chains.setdefault(key, label)
        dates.setdefault(key, row["sourceDay"])
        (upcoming if row["starts"] > day else items).append(row)
    nemlig_codes.attach(items, day)
    supplement.additional(items, chains, dates, day)
    members.attach(items, chains, dates, day)
    stock = bilkatogo.attach(items, chains, dates, day)
    supplement.attach_salling(items, day)
    bilkatogo.apply_stock(items, stock, sold_out)
    wolt.attach(items, chains, dates, day)
    areas = wolt.areas(chains)
    spar.attach(items, chains, dates, areas, day)
    webshops.attach(items, chains, dates, day, areas=areas)
    retail.attach(items, day)
    leaflets.attach(items, upcoming, chains, dates, day)
    tjek.attach(items, upcoming, chains, dates, day, direct)
    salling_flyers.attach(items, upcoming, day)
    print_flyers.attach(items, upcoming, chains, dates, day)
    etilbudsavis.attach(items, upcoming, chains, dates, day, skip_editions=direct)
    incito.attach(items, upcoming, day)
    for ad in items + upcoming:
        if ad.get("source") == "salling-flyer":
            chains.setdefault(
                ad["store"], "Føtex" if ad["store"] == "fotex" else "Bilka"
            )
            dates.setdefault(ad["store"], ad["sourceDay"])
    for key in restricted.keys() - COLLECTORS.keys():
        shop = sources[key].retailer
        if shop in chains or shop in STORES:
            raise ValueError(f"{key}: existing retailer ID")
    for collector in selected:
        if collector.id in COLLECTORS:
            continue
        shop = collector.retailer
        if shop in chains or shop in STORES:
            raise ValueError(f"{collector.id}: existing retailer ID")
        for row in cached_offers(collector, day, selection):
            chains[shop] = collector.label
            dates[shop] = max(dates.get(shop, ""), row["sourceDay"])
            row["qty"], row["unit"] = measure(row["name"])
            items.append(row)
    checks.extend(items, chains, dates, day, sold_out=sold_out)
    enrich(items)
    enrich(upcoming)
    flyer_limits(items, day)
    for row in upcoming:
        row["upcoming"] = True
    product_groups.assign(items + upcoming)
    for row in items:
        if row.get("flyer") and not row.get("source"):
            row["source"] = "hverdag"
        if row["store"] in {"bilkatogo", "nemlig"}:
            row["online"] = True
    ledger.record(items, DATA / "history.sqlite", preview="--preview" in sys.argv)
    archive.attach_daglige(items, entries, DATA / "nemlig-archive.json")
    archive.attach_observations(items)
    patterns.attach(items, day)
    all_rows = (
        items
        + upcoming
        + [row for source in restricted.values() for row in source["items"]]
    )
    if len({i["id"] for i in all_rows}) != len(all_rows):
        raise ValueError("Duplicate listing identifier")
    if not items or any(
        (row["price"] <= 0 or row["store"] not in chains) for row in items + upcoming
    ):
        raise ValueError("Invalid catalogue row")
    if any(calendar_status(row, day) != "current" for row in items) or any(
        calendar_status(row, day) != "upcoming" for row in upcoming
    ):
        raise ValueError("Offer is in the wrong date window")
    manifest = DATA / "catalogue.json"
    if "--preview" not in sys.argv and (DATA / "dk.gz").exists() and manifest.exists():
        published = json.loads(manifest.read_bytes())
        if len(items) < published["current"] * 0.6:
            raise ValueError(
                "Substantial coverage loss. Inspect --cached --preview before publishing."
            )
    ledger.daily_observations(
        items, DATA / "history.sqlite", day, preview="--preview" in sys.argv
    )
    out = {
        "stores": chains,
        "directory": branches.load(chains, day),
        "areas": dict(sorted(areas.items(), key=lambda entry: entry[1]["name"])),
        "dates": dates,
        "day": day,
        "items": items,
        "upcoming": upcoming,
        "soldOut": sold_out,
    }
    if "--preview" not in sys.argv:
        previous.remember(DATA, items)
        previous.remember(DATA, previous.observations(DATA))
        flyer_history.record(DATA, day, items + upcoming)
        review = {}
        references.remember_missing(
            DATA / "dk.gz",
            DATA / "references.sqlite",
            {r["id"] for r in items + upcoming},
            day,
            review=lambda previous: review.update(
                source_health.changes(previous, items)
            ),
        )
    snapshot.publish(DATA / ("preview.gz" if "--preview" in sys.argv else "dk.gz"), out)
    if "--preview" not in sys.argv:
        visibility.publish(DATA / "dk.gz", rules, restricted)
        save(
            manifest,
            {
                "current": len(items),
                "upcoming": len(upcoming),
                "day": day,
                "dates": dates,
                "review": review,
                "change_points": sum(len(r.get("h", ())) for r in items),
            },
        )
        if os.getenv("PRICESCOUT_PURGE_ORIGIN"):
            from edge import after_publish

            after_publish(DATA / "dk.gz")
    print(len(items), dates)


def run():
    # Do not let a manual rebuild race the daily worker's file replacements.
    DATA.mkdir(exist_ok=True)
    with closing(sqlite3.connect(DATA / "catalogue-lock.sqlite", timeout=0)) as mutex:
        try:
            mutex.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as error:
            raise SystemExit("Another catalogue update is running") from error
        rules = visibility.policy(DATA)
        sources = registry(offline="--cached" in sys.argv, rules=rules)
        if "--cached" not in sys.argv:
            download(sources)
        build(sources, rules)
        if "--cached" not in sys.argv and "--preview" not in sys.argv:
            from sync_store import purge_expired

            purge_expired()
            if os.environ.get("PRICESCOUT_PUSH_ORIGIN"):
                from notifications import after_publish

                after_publish(DATA / "dk.gz", today().isoformat())


if __name__ == "__main__":
    run()
