"""Conservative name matches for browsing only. Never assign a barcode to an ad."""

import gzip
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

from paths import DATA

ROOT = Path(__file__).resolve().parents[1]


def label(text):
    return " ".join(
        re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text).casefold())
    )


BRANDS = tuple(
    label(s) + " "
    for s in json.loads((ROOT / "shared/dk-flyer-brands.json").read_bytes())
)
UNSAFE = re.compile(
    r"\b(fl var|flere|varianter|eller|økologisk|øko|sukkerfri|alkoholfri|uden|light|zero|mix selv|frit valg)\b"
)


def signature(row):
    title, _, detail = row["name"].partition(" · ")
    if (row.get("pieces") or row.get("packCount") or 1) != 1 or UNSAFE.search(
        label(detail)
    ):
        return None
    return (label(title), row["qty"], row["unit"])


def proposals(rows):
    anchors = defaultdict(lambda: defaultdict(list))
    flyers = []
    for row in rows:
        if not row.get("qty"):
            continue
        if row.get("flyer"):
            if (
                not row.get("codes")
                and not row.get("productKey")
                and not row.get("variants")
            ):
                flyers.append(row)
        elif (
            row.get("productKey")
            and not row.get("upcoming")
            and (key := signature(row))
        ):
            anchors[key][row["productKey"]].append(row)
    for row in flyers:
        key = signature(row)
        if not key or key not in anchors:
            continue
        targets = anchors[key]
        if len(targets) != 1 or not key[0].startswith(BRANDS):
            yield row, None
            continue
        product, group = next(iter(targets.items()))
        if any(
            row.get(k) is not None
            and any(r.get(k) not in (None, row[k]) for r in group)
            for k in ("container", "abv", "flavour")
        ):
            yield row, None
            continue
        yield row, product


if __name__ == "__main__":
    # A local review queue. Never promote unreviewed names from this report.
    with gzip.open(DATA / "dk.mobile.gz") as stream:
        items = json.load(stream)["items"]
    for row, product in proposals(items):
        if not product:
            print(row["id"], row["name"], row["qty"], row["unit"], sep="\t")
