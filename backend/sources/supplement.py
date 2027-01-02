"""Attach retailer metadata by source IDs. Keep uncertain associations separate."""

import json
import re
from collections import defaultdict
from datetime import date, timedelta
from hashlib import sha256
from urllib.parse import urlparse

from products import MONSTER_WHITE, fold, measure, ore, valid_gtin
from sources import madpris


def safe_url(url):
    if url and url.startswith("https://") and urlparse(url).hostname:
        return url
    return None


def observed(row, day, max_age=3):
    stamp = row.get("price_last_seen_at")
    if (
        row.get("price_status") != "observed"
        or not stamp
        or not row.get("price")
        or row["price"] <= 0
    ):
        return False
    if row.get("valid_from") and row["valid_from"] > day:
        return False
    if row.get("valid_to") and row["valid_to"] < day:
        return False
    return (
        (date.fromisoformat(day) - timedelta(days=max_age)).isoformat() <= stamp <= day
    )


def label_size(name, size):
    parsed = measure(size or "")
    stated = measure(name)
    if stated[0] and parsed[0] and stated != parsed:
        return 0, ""
    return stated if stated[0] else parsed


def rated_count(entry, qty, unit):
    """Is there a unique small whole pack consistent with the quoted unit rate?

    The feed sometimes describes a single can in size and a sealed carton
    in price. Require the price, rate, size and currency of the same seller.
    This is supporting evidence, never authority to invent a package size.
    """
    text = entry.get("unit_price") or entry.get("unit") or ""
    if not isinstance(text, str) or qty <= 0 or unit not in {"ml", "g"}:
        return None
    m = re.fullmatch(r"(\d{1,5}[.,]\d\d)\s*kr/(kg|l)\.?", text.strip(), re.IGNORECASE)
    if not m or (unit == "g") != (m[2].lower() == "kg"):
        return None
    price = ore(entry["price"])
    rate = ore(m[1].replace(",", "."))
    if not rate or price <= 0:
        return None
    # Allow rounding to the nearest hundredth of a krone per litre or kg.
    counts = [
        n
        for n in range(1, 31)
        if n * qty <= 25000 and 2 * abs(price * 1000 - rate * qty * n) <= qty * n
    ]
    return counts[0] if len(counts) == 1 else None


def possible_pack(entry, qty, unit):
    if (
        not qty
        or not unit
        or re.search(
            r"\b(?:sodastream|soda mix|koncentrat|til opblanding|saft|sirup)\b",
            entry["name"],
            re.IGNORECASE,
        )
    ):
        return None
    count = rated_count(entry, qty, unit)
    if count and count > 1:
        return count
    return None


def contradicts_price(label, qty, unit, price):
    """Some third-party Coop flyers pair a regular amount with a member
    unit price. A conflict disqualifies that observation. Do not infer the
    correct amount or membership eligibility from the unit price alone.
    """
    rates = re.findall(
        r"\b(kg|liter|stk\.?)[ -]?pris\s+(\d{1,4},\d\d)\b", label, re.IGNORECASE
    )
    if len(rates) != 1 or re.search(
        r"\b(?:maks|max|heraf|pr\.? stk\.? ved køb)\b", label, re.IGNORECASE
    ):
        return False
    dim, raw = rates[0]
    if dim.lower().startswith("stk"):
        counts = re.findall(r"\b(\d{1,2})\s+stk\b", label, re.IGNORECASE)
        if len(counts) != 1 or re.search(r"\d\s*[-–/]\s*\d+\s*stk", label):
            return False
        scale = int(counts[0])
    else:
        if not qty or unit != ("ml" if dim.lower() == "liter" else "g"):
            return False
        scale = qty / 1000
    rate = ore(raw.replace(",", "."))
    return bool(scale and rate and abs(rate * scale - price) > max(2, scale))


def make_row(row, day, store, *, scan_code=None):
    """Expand a single seller observation. One per seller, pack and set of terms."""
    start, end = row.get("valid_from"), row.get("valid_to")
    stamp = row.get("price_last_seen_at")
    if not observed(row, day) or not row["name"]:
        return None
    flyer = store in (*madpris.COOP.values(), "letkob", "abc")
    if flyer and not (start and end):
        return None
    if row.get("lidl_availability") in {"future", "out_of_stock"}:
        return None
    name = " ".join(row["name"].split())
    brand = row.get("brand") or ""
    if brand and fold(brand) not in fold(name) and not flyer:
        name = f"{brand} {name}"
    desc = " ".join((row.get("desc") or "").split())
    size = row.get("size") or ""
    if flyer:
        name += (" · " + desc) if desc else ""
        qty, unit = measure(name)
    else:
        qty, unit = label_size(name, size)
        if size and size.casefold() not in name.casefold():
            name += f" · {size}"
    code = row.get("ean")
    codes = [code] if valid_gtin(code) else []
    if scan_code:
        if scan_code not in codes:
            return None
        uid = f"{store}-ean-{scan_code}"
    else:
        token = "|".join(
            (str(row["group"]), str(row.get("url") or ""), name, str(start or ""))
        )
        uid = f"{store}-mp-" + sha256(token.encode()).hexdigest()[:16]
    p = ore(row["price"])
    if store in madpris.COOP.values() and contradicts_price(desc, qty, unit, p):
        return None
    new = {
        "store": store,
        "id": uid,
        "name": name,
        "qty": qty,
        "unit": unit,
        "price": p,
        "codes": codes,
        "source": "madpris",
        "sourceDay": stamp,
        "h": [] if flyer else [[stamp.replace("-", ""), p]],
        "image": safe_url(row.get("img") or row.get("image_url")),
        "link": safe_url(row.get("url")),
        "category": row.get("category") or "",
        "sale": flyer or (row.get("old_price") or 0) > row["price"],
    }
    if flyer:
        new.update(flyer=True, starts=start, ends=end)
        if m := re.search(
            r"ma(?:ks|x)\.?\s+(\d+)\s+(?:stk|pakker|flasker)", desc, re.IGNORECASE
        ):
            new["limit"] = int(m[1])
    elif store in madpris.SPECIALISTS.values():
        new["online"] = True
    elif store in {"fotex", "bilkatogo"} and codes:
        n = possible_pack(row, qty, unit)
        if n and (qty, unit) == measure(size):
            # Withhold the per-piece amount until separate evidence for
            # this barcode confirms the total. Also applies to live checks.
            new.update(
                ratePack={"count": n, "size": qty, "unit": unit},
                qty=0,
                unit="",
                sizeConflict=True,
            )
    return new


def additional(items, chains, dates, day, cache=madpris.CACHE):
    added = set()
    for path in [cache / f"{key}.json" for key in ["coop", "extra", "abc"]]:
        if not path.exists():
            continue
        for observation in json.loads(path.read_bytes()):
            label = observation["store"]
            if label not in madpris.STORES or label in madpris.SALLING:
                continue
            store = madpris.STORES[label]
            row = make_row(observation, day, store)
            if not row or row["id"] in added:
                continue
            added.add(row["id"])
            items.append(row)
            chains.setdefault(store, label)
            dates[store] = max(dates.get(store, ""), row["sourceDay"])


def brand_name(text):
    return fold(text).split(" ")[0] if text else ""


def attach(row, entry, kind):
    code = entry.get("ean")
    if not valid_gtin(code):
        return
    direct = row.get("codeSource") == "bilkatogo-product"
    if direct and code.zfill(14) not in {c.zfill(14) for c in row["codes"]}:
        # A conflicting observation cannot describe this pack or its terms.
        return
    q, u = measure(entry.get("size") or "")
    count = re.search(
        r"\b(\d{1,2})\s*(?:[x×]\s*\d|[- ]?(?:pk|pak|stk)\b)", row["name"], re.IGNORECASE
    )
    rated = possible_pack(entry, q, u) if kind == "sku" else None
    stated = int(count[1]) if count else None
    n = stated or rated
    if (
        kind == "sku"
        and n
        and q
        and 1 < n <= 48
        and not row.get("sizeConflict")
        and row["unit"] == u
        and row["qty"] == q * n
        and (not rated or rated == n)
        and (stated or (u == "ml" and q >= 100) or (u == "g" and q >= 10 and n <= 12))
    ):
        # The primary retailer SKU already reports the full package amount.
        row["reportedUnitMl" if u == "ml" else "reportedUnitG"] = q
        row.update(packCount=n, packSource="sku-label" if stated else "sku-rate")
        q = row["qty"]
    if (
        code in MONSTER_WHITE
        and row["qty"] == MONSTER_WHITE[code] * 500
        and row["unit"] == "ml"
    ):
        # The retailer sometimes gives per-can volume instead of sealed pack volume.
        q = row["qty"]
    if (
        q
        and row["qty"]
        and (u != row["unit"] or abs(q - row["qty"]) > row["qty"] * 0.03)
    ):
        return
    if kind == "sku":
        if not direct:
            row.update(codes=[code], codeSource="madpris-sku")
        row["link"] = safe_url(entry["url"])
    else:
        row.update(possibleCodes=[code], codeSource="madpris-" + kind)
    if not row.get("image"):
        row["image"] = safe_url(entry["img"])
    row["category"] = entry.get("category", "")
    if not row["qty"] and q and not row.get("sizeConflict"):
        row["qty"], row["unit"] = q, u
        row["sizeSource"] = "madpris"
    if row["price"] != ore(entry["price"]):
        row["otherObservation"] = {
            "price": ore(entry["price"]),
            "day": entry["price_last_seen_at"],
            "source": "madpris",
        }


def retailer_id(store, link):
    """Only take a retailer SKU from its own product URL."""
    host = {
        "fotex": "www.foetex.dk",
        "bilkatogo": "www.bilkatogo.dk",
        "nemlig": "www.nemlig.com",
    }.get(store)
    url = urlparse(link or "")
    if host and url.hostname == host and (m := re.search(r"/([0-9]+)/?$", url.path)):
        return store + "-" + m[1]
    return None


def salling_records(day, cache):
    variants = defaultdict(dict)
    skus = defaultdict(dict)
    for path in sorted(cache.glob("salling-*.json")):
        for record in json.loads(path.read_bytes()):
            store = madpris.SALLING.get(record["store"])
            if (
                not store
                or not observed(record, day, 28)
                or not valid_gtin(record["ean"])
            ):
                continue
            if store == "netto":
                key = (fold(record["name"]), *measure(record["size"] or ""))
                variants[key][record["ean"]] = record
                continue
            if uid := retailer_id(store, record.get("url")):
                skus[uid][record["ean"]] = record
    return skus, variants


def bilkatogo_candidates(day, present, cache=madpris.CACHE):
    """Prioritise advertised reductions among the secondary-only online prices."""
    skus, _ = salling_records(day, cache)
    candidates = []
    for uid, choices in skus.items():
        if not uid.startswith("bilkatogo-") or len(choices) != 1:
            continue
        sku = uid.removeprefix("bilkatogo-")
        if sku in present:
            continue
        entry = next(iter(choices.values()))
        if row := make_row(entry, day, "bilkatogo"):
            candidates.append((not row["sale"], sku))
    return [sku for _, sku in sorted(candidates)]


def attach_salling(items, day, cache=madpris.CACHE):
    """Match Føtex/BilkaToGo by retailer SKU, never by merged group ID.
    For Netto only suggest a code if the name and amount are unique on both sides.
    """
    exact = {}
    netto = defaultdict(list)
    for row in items:
        if row.get("flyer"):
            continue
        if row["store"] in ("fotex", "bilkatogo"):
            exact[row["id"]] = row
        elif row["store"] == "netto" and row["qty"]:
            netto[(fold(row["name"].split(" · ")[-1]), row["qty"], row["unit"])].append(
                row
            )
    skus, variants = salling_records(day, cache)
    for uid, choices in skus.items():
        if len(choices) == 1:
            source = next(iter(choices.values()))
            if uid not in exact:
                item = make_row(source, day, madpris.SALLING[source["store"]])
                if item:
                    item["id"] = uid
                    item["codeSource"] = "madpris-sku"
                    items.append(item)
                continue
            item = exact[uid]
            primary = fold(item["name"])
            if fold(source["name"]) in primary or (
                brand_name(source["brand"])
                and brand_name(source["brand"]) in primary.split()
            ):
                attach(item, source, "sku")
    for key, choices in variants.items():
        current = netto.get(key, [])
        if len(current) == len(choices) == 1:
            source = next(iter(choices.values()))
            row = current[0]
            brand = brand_name(source.get("brand"))
            if brand and brand == brand_name(row["name"]):
                attach(row, source, "label")
    netto_evidence(items, variants, day)


def netto_evidence(items, variants, day):
    """Keep the per-seller barcode observation separate from the inferred Netto SKU.

    No price change history or old SKU is assigned a barcode by name matching.
    A same-amount, same-price twin can be hidden in result lists, with a link
    back to the original evidence on the product page.
    """
    by_code = defaultdict(list)
    for choices in variants.values():
        for code, source in choices.items():
            if observed(source, day):
                by_code[code].append(source)
    inferred = {
        c: i for i in items if i["store"] == "netto" for c in i.get("possibleCodes", ())
    }
    for code, offers in by_code.items():
        if len(offers) != 1:
            continue
        row = make_row(offers[0], day, "netto", scan_code=code)
        if not row:
            continue
        row.update(id=f"netto-ean-{code.zfill(14)}", codeSource="madpris-ean")
        other = inferred.get(code)
        if (
            other
            and row["qty"]
            and (row["qty"], row["unit"], row["price"])
            == (other["qty"], other["unit"], other["price"])
        ):
            row["suggestedListing"] = other["id"]
            other["barcodeListing"] = row["id"]
        items.append(row)
