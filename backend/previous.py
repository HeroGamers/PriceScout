"""Last recorded prices for discovery only. Never feed these into basket totals."""

import json
import sqlite3
from contextlib import closing

from products import fold, global_code, ore
from sources import madpris
from spelling import searchable, unaccent


def remember(data, rows):
    with closing(sqlite3.connect(data / "previous.sqlite", timeout=15)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS previous (
            code TEXT, store TEXT, name TEXT, search TEXT, price INTEGER, day TEXT,
            PRIMARY KEY(code, store))""")
        db.executemany(
            """INSERT INTO previous VALUES(?,?,?,?,?,?)
            ON CONFLICT(code,store) DO UPDATE SET name=excluded.name,
            search=excluded.search,price=excluded.price,day=excluded.day
            WHERE excluded.day > previous.day""",
            (
                (
                    key,
                    r["store"],
                    r["name"],
                    searchable(fold(unaccent(r["name"]))),
                    r["price"],
                    r["sourceDay"],
                )
                for r in rows
                if not any(
                    r.get(k)
                    for k in (
                        "flyer",
                        "member",
                        "bundle",
                        "fromPrice",
                        "groupOffer",
                        "variableWeight",
                        "sizeConflict",
                        "area",
                        "upcoming",
                    )
                )
                and r.get("sourceDay")
                and r.get("price", 0) > 0
                for code in r.get("codes", [])
                if (key := global_code(code))
            ),
        )


def observations(data):
    for path in sorted((data / "madpris").glob("salling-*.json")):
        for record in json.loads(path.read_bytes()):
            store = madpris.SALLING.get(record.get("store"))
            if (
                not store
                or record.get("price_status") != "observed"
                or not record.get("name")
            ):
                continue
            name = record["name"].strip()
            brand = record.get("brand")
            if brand and fold(brand) not in fold(name):
                name = f"{brand} {name}"
            if size := record.get("size"):
                name += f" · {size}"
            yield {
                "name": name,
                "codes": [record.get("ean")],
                "store": store,
                "price": ore(record.get("price")),
                "sourceDay": record.get("price_last_seen_at"),
            }


def search(data, query, day, stores, limit=30):
    path = data / "previous.sqlite"
    words = fold(unaccent(query)).replace("ø", "o").split()
    if not path.exists() or not words or not stores:
        return []
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        terms = " AND ".join("instr(search,?)>0" for _ in words)
        shops = ",".join("?" for _ in stores)
        return [
            {**dict(row), "code": row["code"].removeprefix("0")}
            for row in db.execute(
                f"""SELECT code,store,name,price,day FROM previous
               WHERE day < ? AND store IN ({shops}) AND {terms}
               ORDER BY day DESC,name,code,store LIMIT ?""",
                (day, *stores, *words, limit),
            )
        ]
