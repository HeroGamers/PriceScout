import json
import sqlite3

from extra import bundle, short_date
from ledger import record
from products import global_code, measure, valid_gtin
from sources import supplement, weekly


def test_units():
    assert measure("Pepsi Max · 33 L") == (0, "")
    assert measure("Hakket kød 400-650 g") == (0, "")
    assert measure("2 × 1,5 LT") == (3000, "ml")
    assert measure("0,25 l", 250, "g") == (0, "")
    assert measure("4 x 50 cl. eller 6 x 33 cl.") == (0, "")
    assert measure("Rødvin · Italien / Veneto / 2021 / 0,75 l / årgang") == (750, "ml")
    assert measure("2.000 / 2500 ml") == (0, "")
    assert measure("Vin · Tyskland / 2019 / 50-75 cl") == (0, "")
    assert measure("Vand", None, "ml") == (0, "")
    assert short_date("02.01.", "2026-12-29") == "2027-01-02"


def test_gtin():
    assert valid_gtin("5060337502290")
    assert global_code("5060337502290") == global_code("05060337502290")
    assert not valid_gtin("5060337502291")
    assert not valid_gtin("00000000")
    assert not valid_gtin("abc")
    assert not global_code("2000000000008")


def test_nemlig_multibuy():
    assert bundle([{"text": "Mix 2 stk. 110,-"}], 6095) == {
        "count": 2,
        "price": 11000,
        "label": "Mix 2 stk. 110,-",
    }
    assert bundle([{"text": "Priskup"}], 1000) is None
    assert bundle([{"text": "3 stk. 50,-"}], 1000) is None


def test_nemlig_later_sold_out_shelf_wins_and_restock_recovers(tmp_path, monkeypatch):
    import os
    from datetime import UTC, datetime

    import extra

    monkeypatch.setattr(extra, "DATA", tmp_path)
    day = "2026-12-27"
    stamp = datetime(2026, 12, 27, 8, tzinfo=UTC).timestamp()

    def shelf(name, when, status):
        state = {
            "id": "123456",
            "currency": "DKK",
            "title": "Æbleskiver",
            "price": 500,
            "priceOriginal": 2000,
            "availability": {"type": status},
        }
        path = tmp_path / f"nemlig-{name}.html"
        path.write_text(f'<script id="ng-state">{json.dumps(state)}</script>')
        os.utime(path, (when, when))

    shelf("tilbud", stamp, "Available")
    (before,) = extra.online(day)
    assert before["sale"]
    shelf("frost", stamp + 60, "SoldOut")
    sold_out = {}
    assert not extra.online(day, sold_out=sold_out)
    assert sold_out == {"nemlig-123456": day}
    shelf("kager", stamp + 120, "Available")
    shelf("future", stamp + 86400, "SoldOut")
    current = {}
    assert extra.online(day, sold_out=current) == [before]
    assert current == {}


def test_specialist_history(tmp_path):
    path = tmp_path / "history.sqlite"

    def observation(day, p, name="Coffee"):
        i = {
            "id": "a",
            "name": name,
            "qty": 500,
            "unit": "g",
            "store": "nemlig",
            "codes": [],
            "h": [[day, p]],
        }
        record([i], path)
        return i["h"]

    observation("20261201", 30)
    observation("20261201", 30)
    observation("20261202", 30)
    record([], path)
    assert observation("20261204", 45) == [["20261204", 45], ["20261201", 30]]
    assert observation("20261205", 50, "Tea") == [["20261205", 50]]
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT COUNT(*) FROM prices").fetchone() == (4,)


def test_reject_stale_and_unconfirmed():
    row = {"price_last_seen_at": "2026-12-26", "price": 8, "price_status": "observed"}
    assert supplement.observed(row, "2026-12-27")
    assert not supplement.observed(row, "2027-01-02")
    assert not supplement.observed(
        {**row, "price_status": "reverted_to_normal"}, "2026-12-27"
    )
    assert not supplement.observed({**row, "valid_to": "2026-12-26"}, "2026-12-27")


def test_public_flyer(tmp_path):
    offer = {
        "id": 123,
        "chain": {"id": 218},
        "countryCode": "DK",
        "currency": "DKK",
        "startDate": "2026-12-29",
        "endDate": "2026-12-31",
        "brand": {"name": "Pepsi Max"},
        "productName": {"productName": "Cola"},
        "units": 24,
        "quantity": "0.33",
        "quantityType": "ltr.",
        "quantityUnitCode": "LTR",
        "price": "69.00",
        "pricePerFullUnitOfQuantityType": "8.71",
        "definedDescription": [{"value": "App-Medlemspris"}],
    }
    (tmp_path / "superbrugsen.json").write_text(json.dumps({"items": [offer, offer]}))
    [(name, row)] = weekly.offers("2026-12-27", tmp_path)
    assert name == "SuperBrugsen"
    assert row["member"] and row["qty"] == 7920 and row["unit"] == "ml"
    assert row["price"] == 6900 and row["starts"] == "2026-12-29"
    assert not list(weekly.offers("2027-01-01", tmp_path))
    assert weekly.parse({**offer, "isBorderShop": True}, "2026-12-27") is None


def test_dated_flyer_review_is_scoped_to_the_pictured_offer():
    from products import enrich

    image = "https://static.tilbudsugen.dk/1st-retail/2026/51/66969/Meny522026-1_11_3318x5026_4953x6953_zoom.jpg"
    item = {
        "id": 11448092,
        "chain": {"id": 151},
        "countryCode": "DK",
        "currency": "DKK",
        "productVariant": {"id": 409985},
        "brand": {"name": "Ultra Energy", "parentName": "Monster"},
        "productName": {"productName": "Energidrik 8 pk."},
        "startDate": "2026-12-01",
        "endDate": "2026-12-31",
        "price": "79.00",
        "units": 8,
        "quantity": "0.5",
        "unitType": "ds.",
        "quantityType": "ltr.",
        "quantityUnitCode": "LTR",
        "imageUrl": image,
    }
    row = weekly.parse(item, "2026-12-26")
    enrich([row])
    assert row["picturedVariant"] == "Monster Ultra White"
    assert row["pieces"] == 8 and row["pieceSize"] == 500
    assert row["deposit"] == 800 and row["depositSource"] == "pant-a"
    assert not row["codes"] and row["groupOffer"] and row["variants"]
    assert row["image"].endswith("_zoom.jpg&w=640&q=75")
    assert weekly.picture({"imageUrl": "https://elsewhere.test/other.jpg"}) is None
    for different in (
        {"id": 11448091},
        {"chain": {"id": 218}},
        {"imageUrl": image.replace("5026", "5027")},
        {"units": 4},
        {"quantity": "0.33"},
        {"endDate": "2027-01-03"},
        {"productVariant": {"id": 5}},
        {"unitType": "fl."},
    ):
        other = weekly.parse({**item, **different}, "2026-12-26")
        assert "picturedVariant" not in other and "deposit" not in other


def test_categories_do_not_promote_concentrate_or_ambiguous_pack():
    from products import enrich

    def make(name, qty, unit="ml"):
        return {
            "id": name,
            "name": name,
            "store": "test",
            "qty": qty,
            "unit": unit,
            "codes": [],
        }

    rows = [
        make("SodaStream Pepsi Max soda mix · 9 L", 9000),
        make("Pepsi Max · Lime", 1500),
        make("Pepsi Max · 6 pk.", 1980),
        make("Capri Sun · Monster Alarm", 2000),
        make("Monster Ultra Energy Energidrik 12 pk. · 0,5 ltr", 500),
        make("Hakket oksekød 8-12 %", 400, "g"),
        make("Smørbar ost", 300, "g"),
        make("Starbucks Nespresso · 12x57g · Kaffekapsler", 684, "g"),
        make("Max 1500 ml - Pepsi", 1500),
        make("Max 6 stk. Pepsi", 1500),
    ]
    enrich(rows)
    assert rows[0]["kind"] == "concentrate"
    assert rows[1]["family"] == "pepsi max lime"
    assert rows[2]["pieces"] == 6 and rows[2]["pieceSize"] == 330
    assert "kind" not in rows[3]
    assert not rows[4]["qty"] and rows[4]["sizeConflict"]
    assert rows[5]["fatMax"] == 12
    assert "kind" not in rows[6]
    assert not rows[7]["qty"] and rows[7]["sizeConflict"]
    assert rows[8]["family"] == "pepsi max" and rows[8]["kind"] == "pepsi-max"
    assert rows[9]["kind"] == "pepsi"


def test_netto_keeps_code_evidence_separate_from_historical_sku():
    from market import distinct

    code = "5741000123676"
    sku = {
        "store": "netto",
        "id": "netto-id",
        "codes": [],
        "name": "Pepsi · Pepsi Max",
        "price": 2053,
        "possibleCodes": [code],
        "qty": 1500,
        "unit": "ml",
        "h": [["20241224", 1000]],
    }
    record = {
        "store": "Netto",
        "ean": code,
        "name": "Pepsi Max",
        "size": "1.5 l",
        "price": 20.53,
        "price_status": "observed",
        "price_last_seen_at": "2026-12-26",
    }
    items = [sku]
    supplement.netto_evidence(items, {"label": {code: record}}, "2026-12-27")
    assert len(items) == 2 and not sku["codes"]
    added = items[-1]
    assert added["suggestedListing"] == sku["id"] and added["codes"] == [code]
    assert added["h"] == [["20261226", 2053]]
    assert distinct([sku, added]) == [added]
    assert distinct([sku]) == [sku]


def test_machine_read_flyer_terms():
    from sources.leaflets import catalogues, price_terms, window

    tags = '<av-catalogue url="https://brugsen.dayli.se/ugen-1"></av-catalogue><av-catalogue url="https://unused.test/p"></av-catalogue>'
    assert list(catalogues(tags)) == ["https://brugsen.dayli.se/ugen-1"]
    assert window("Gælder fredag.", "2026-12-27", "2026-12-31") is None
    assert window("Sælges fra 30/12.", "2026-12-27", "2026-12-31") == (
        "2026-12-30",
        "2026-12-31",
    )
    single = {
        "title": "Laks",
        "price": 42,
        "description": "125 g. Kg-pris 336,00. Begrænset parti.",
    }
    terms = price_terms("brugsen", single)
    assert terms and terms[:3] == (4200, 125, "g") and terms[-1]["checkedRate"]
    assert price_terms("brugsen", {**single, "price": 19}) is None
    drink = {
        "title": "Vin",
        "price": 59,
        "description": "220,00 pr. fl. v/1. Kun pr. fl. v/6.",
    }
    offer = price_terms("philipsonwine", drink)
    assert offer and offer[0] == 22000 and offer[-1]["bundle"]["price"] == 35400
    assert (
        price_terms("philipsonwine", {**drink, "description": "Vin uden beskrivelse"})
        is None
    )


def test_archive_avoids_overlapping_and_assumed_sizes(tmp_path):
    from market import Market
    from sources import archive

    item: dict = {
        "store": "nemlig",
        "id": "nemlig-5003525",
        "name": "Pepsi Max · 1,50 l / Pepsi",
        "qty": 1500,
        "unit": "ml",
        "h": [["20261227", 1800]],
        "price": 1800,
        "codes": [],
    }
    archive.record(
        item,
        [("20261227", 1100), ("20250108", 1000), ("20250105", 1000)],
        "dagligepriser",
    )
    expected = [["20261227", 1800], ["20250105", 1000]]
    assert item["h"] == expected
    assert item["historySources"][0]["count"] == 1
    point = {
        "store": "Nemlig",
        "price_dkk": 8,
        "canonical_amount": 1500,
        "canonical_unit": "ml",
        "recorded_at": "2026-12-15",
        "size_provenance": "assumed_current",
        "observation_confidence": "legacy_daily_snapshot",
    }
    product = {
        "store": "Nemlig",
        "name": "Pepsi Max",
        "size": "1,50 l",
        "url": "https://www.nemlig.com/pepsi-max-5003525",
    }
    (tmp_path / "history-0.json").write_text(
        json.dumps(
            [
                {
                    "record": product,
                    "observations": [
                        point,
                        {**point, "recorded_at": "2026-12-27"},
                        {**point, "recorded_at": "2026-12-18", "canonical_amount": 500},
                        {**point, "recorded_at": "2026-12-01", "store": "Coop"},
                    ],
                }
            ]
        )
    )
    archive.attach_observations([item], tmp_path)
    assert item["h"] == expected and item["legacyHistory"] == [["20261215", 800]]
    market = Market(
        {
            "items": [item],
            "day": "2026-12-27",
            "stores": {"nemlig": "Nemlig"},
            "dates": {"nemlig": "2026-12-27"},
        }
    )
    older = market.history(item, 0)
    assert (
        older["summary"]["low"] == 1000
        and older["older_assumed_size"][0]["price"] == 800
    )
    assert market.history(item, 10)["older_assumed_size"] == []
    assert "legacyHistory" not in market.render(item)


def test_refresh_survives_reload(tmp_path):
    import os
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from main import refresh_due

    file = tmp_path / "collection.json"
    now = datetime(2026, 12, 27, 10, 15, tzinfo=ZoneInfo("Europe/Copenhagen"))
    assert not refresh_due(now.replace(hour=9), file)
    assert refresh_due(now, file)
    file.write_text("test")
    os.utime(file, (now.timestamp(), now.timestamp()))
    assert not refresh_due(now.replace(hour=11), file)
    assert refresh_due(now.replace(day=28), file)


def test_pack_volume_requires_agreeing_pack_code_family_and_label():
    from products import enrich

    def rows(name="Pepsi Max"):
        return [
            {
                "id": "a",
                "store": "a",
                "codes": ["5741000119037"],
                "name": "Pepsi Max · 6 stk · 1,98 L",
                "qty": 1980,
                "unit": "ml",
            },
            {
                "id": "b",
                "store": "b",
                "codes": ["5741000119037"],
                "name": name + " · 0,33 l",
                "qty": 330,
                "unit": "ml",
                "source": "madpris",
                "codeSource": "madpris-sku",
            },
        ]

    items = rows()
    enrich(items)
    assert (
        items[1]["qty"] == 1980
        and items[1]["pieces"] == 6
        and items[1]["sizeSource"] == "pack-gtin"
    )
    assert not any(i.get("sizeConflict") for i in items)
    mismatch = rows("Pepsi Max Lime")
    enrich(mismatch)
    assert mismatch[1]["qty"] == 330 and mismatch[1]["sizeConflict"]
    uncertain = rows()
    uncertain[0]["name"] = "Pepsi Max"
    enrich(uncertain)
    assert uncertain[1]["qty"] == 330 and uncertain[1]["sizeConflict"]


def test_dilution_volume_cannot_set_the_unit_price():
    from products import enrich

    drink = {
        "name": "FUN Light · Pære 5 l. blandet · Pæredrik til opblanding",
        "store": "fotex",
        "codes": ["5701018050944"],
        "qty": 5000,
        "unit": "ml",
    }
    alone = drink.copy()
    enrich([alone])
    assert alone["preparedMl"] == 5000 and not alone["qty"] and not alone["unit"]
    bottle = dict(drink, store="other", name="Fun Light Pære 0.5 L", qty=500)
    mixed = drink.copy()
    enrich([mixed, bottle])
    assert mixed["qty"] == 500 and mixed["sizeSource"] == "gtin"
    assert mixed["preparedMl"] == 5000 and not mixed.get("sizeConflict")
    for unreliable in [dict(bottle, qty=5000), dict(bottle, unit="g")]:
        fresh = drink.copy()
        enrich([fresh, unreliable])
        assert not fresh["qty"]
    carton = dict(
        drink,
        name="Sun Safari Fruits 2ml - Capri-Sun",
        source="wolt",
        store="market",
        category="Juice",
        qty=2,
        codes=["4000177622001"],
    )
    enrich(
        [carton, dict(carton, store="other", name="Capri Sun Safari 10-Pk", qty=2000)]
    )
    assert (carton["qty"], carton["pieces"], carton["pieceSize"]) == (2000, 10, 200)


def test_reported_carton_requires_consistent_pack_and_volume_evidence():
    from products import enrich

    offer = {
        "name": "Carlsberg · Carlsberg Pilsner 18x0,33cl",
        "store": "fotex",
        "codes": ["5740700974960"],
        "qty": 0,
        "unit": "",
        "reportedPackMl": 5940,
        "sizeConflict": True,
        "codeSource": "madpris-sku",
    }
    pack = {
        "name": "Carlsberg Pilsner 18-Pk Ds · 594 CL",
        "store": "spar",
        "codes": offer["codes"],
        "qty": 5940,
        "unit": "ml",
    }
    for name in [offer["name"], "Carlsberg Pilsner · 33 cl"]:
        item = dict(offer, name=name)
        enrich([item, pack.copy()])
        assert (item["qty"], item["pieces"], item["pieceSize"]) == (5940, 18, 330)
        assert not item.get("sizeConflict") and item["sizeSource"] == "pack-gtin"
    for change in [
        {"reportedPackMl": 6000},
        {"name": "Carlsberg 12x0,33cl"},
        {"name": "Carlsberg 50 cl"},
        {"codeSource": "unverified"},
        {"codes": ["5741000123676"]},
    ]:
        item = dict(offer, **change)
        enrich([item, pack.copy()])
        assert item["sizeConflict"] and not item["qty"]
    for peers in [
        [],
        [dict(pack, groupOffer=True)],
        [pack.copy(), dict(pack, qty=330)],
    ]:
        item = offer.copy()
        enrich([item, *peers])
        assert item["sizeConflict"] and not item["qty"]


def test_purchase_ceiling_is_not_a_package_size():
    from classification import pack_size

    for extra in [
        "Max. 6 stk. pr. variant",
        "ved køb af flere end 6 stk.",
        "Maks. 6 flasker",
        "højst 4 pakker pr. dag",
    ]:
        i: dict = {
            "name": "Pepsi Max · 1,5 liter. " + extra,
            "kind": "pepsi-max",
            "groupOffer": True,
            "qty": 1500,
            "unit": "ml",
        }
        pack_size(i)
        assert not i.get("pieces") and i["qty"] == 1500
    j: dict = {
        "name": "Pepsi Max 24 Stk · 792 CL",
        "kind": "pepsi-max",
        "qty": 7920,
        "unit": "ml",
    }
    pack_size(j)
    assert j["pieces"] == 24 and j["pieceSize"] == 330
    bottle = {**i, "groupOffer": False, "name": "Pepsi Max · 1,50 l / ex. pant"}
    pack_size(bottle)
    assert bottle["pieces"] == 1 and bottle["pieceSize"] == 1500


def test_drink_pack_search_tokens():
    from query import parse

    for q in [
        "9 x white monster",
        "9×White Monster",
        "9 dåser White Monster",
        "9 White Monster",
    ]:
        spec = parse(q)
        assert spec and spec.count == 9 and spec.kinds == ("monster",)
    size = parse("Pepsi Max 2 x 1,5 l")
    assert size and size.count == 2 and size.qty == 3000
    other = parse("2 flasker Pepsi Max")
    assert other and other.count == 2 and other.kinds == ("pepsi-max",)


def test_wolt_gross_price_deposit_and_availability():
    from sources.wolt import normalized

    raw = {
        "id": "a" * 24,
        "name": "Pepsi Max 1,5 L",
        "unit_info": "1,5 l",
        "barcode_gtin": "05741000123676",
        "price": 2550,
        "deposit": {"amount": 300},
        "unit_price": {"price": 1500, "base": 1, "unit": "litre"},
        "purchasable_balance": 2,
        "max_quantity_per_purchase": 6,
    }

    def get(**changes):
        return normalized(
            {**raw, **changes},
            "kobenhavn",
            "2026-12-27",
            "https://wolt.com/",
            "Sodavand",
        )

    row = get()
    assert row and row["price"] == 2250 and row["deposit"] == 300
    assert (
        row["codes"] == ["5741000123676"]
        and row["qty"] == 1500
        and row["area"] == "kobenhavn"
    )
    assert row["limit"] == 6 and row["online"]
    assert not get(price=2250)
    assert not get(variant="unclear")
    assert not get(disabled_info={"value": "unavailable"})
    assert not get(is_wolt_plus_only=True)
    assert not get(min_quantity_per_purchase=2)
    assert not get(purchasable_balance=0)


def test_webshops_price_units_and_sales():
    from sources.webshops import check_currency, helsam_rows, motatos_rows

    day = "2026-12-27"
    assert check_currency(
        'Shopify.country = "DK"; Shopify.currency = {"active":"DKK","rate":"1.0"};'
    )
    assert not check_currency(
        'Shopify.country = "DK"; Shopify.currency = {"active":"EUR"};'
    )
    item = {
        "product_type": "Fødevarer",
        "title": "Havregryn | 1 kg",
        "handle": "havregryn",
        "variants": [
            {"id": 22, "available": True, "price": "42.95", "grams": 1100},
            {"id": 23, "available": False, "price": "12.95", "grams": 500},
        ],
    }
    rows = list(helsam_rows([item], day))
    assert len(rows) == 1 and rows[0]["qty"] == 1000 and rows[0]["price"] == 4295
    prices = {
        "price": {"amount": 3900, "currency_code": "DKK"},
        "old_price": {"amount": 6600},
        "comparison_price": "39,00 kr./L",
    }
    entry = {
        "stock": 3,
        "sku": "MS8910",
        "title": "Energy 4-pak",
        "size": "250 ml x 4",
        "prices": prices,
    }
    products = {"path": {"alias": "/produkt/energy"}, "computed_variations": [entry]}
    result = list(motatos_rows(products, day))
    assert result[0]["qty"] == 1000 and result[0]["price"] == 3900 and result[0]["sale"]
    assert not list(motatos_rows({**products, "out_of_stock": True}, day))
    assert not list(
        motatos_rows({**products, "computed_variations": [{**entry, "stock": 0}]}, day)
    )


def test_wolt_shelf_allowlist_and_host_backoff(tmp_path, monkeypatch):
    import json

    import httpx
    import pytest

    from sources import wolt

    slug = "superbrugsen-hammerum"
    categories = [
        {
            "name": "Spisekammeret",
            "subcategories": [
                {"name": "Bagning", "slug": "bagning-2"},
                {"name": "Kartofler", "slug": "kartofler-20"},
                {"name": "Mundpleje", "slug": "mundpleje-10"},
                {"name": "Krydderier", "slug": "../bad"},
            ],
        },
        {
            "name": "Stop madspild 🌍",
            "subcategories": [{"name": "Brød", "slug": "brod-9"}],
        },
    ]
    pages = {
        "queries": [
            {
                "queryKey": ["venue", "static", slug],
                "state": {
                    "data": {
                        "venue": {
                            "slug": slug,
                            "country": "DNK",
                            "currency": "DKK",
                            "city": "Herning",
                        }
                    }
                },
            },
            {
                "queryKey": ["venue-assortment", "category-listing", slug],
                "state": {"data": {"categories": categories}},
            },
        ]
    }
    html = (
        '<script type="application/json">'
        + json.dumps(pages, separators=(",", ":"))
        + "</script>"
    )
    assert wolt.menus(html, slug) == {"Bagning": "bagning-2"}
    assert "Kartofler" in wolt.shelves("kobenhavn")
    assert "Bagning" not in wolt.shelves("spar-risskov")
    requests = []

    def limit(request):
        requests.append(request)
        return httpx.Response(429, headers={"Retry-After": "259200"})

    monkeypatch.setattr(wolt.time, "sleep", lambda _s: None)
    with httpx.Client(transport=httpx.MockTransport(limit)) as client:
        start = wolt.time.time()
        with pytest.raises(httpx.HTTPStatusError):
            wolt.collect(client, tmp_path)
        assert float((tmp_path / "pause-until").read_text()) >= start + 259200
        wolt.collect(client, tmp_path)
        assert len(requests) == 1


def test_wolt_regional_source_checks_city_and_exposes_only_configured_areas():
    import json

    import pytest
    from pydantic import ValidationError

    from planner import Filters
    from sources import wolt

    slug = "meny-randers"
    venue = {
        "slug": slug,
        "country": "DNK",
        "currency": "DKK",
        "city": "\u202aRanders\u202c",
    }

    def page():
        queries = [
            {
                "queryKey": ["venue", "static", slug],
                "state": {"data": {"venue": venue}},
            },
            {
                "queryKey": ["venue-assortment", "category-listing", slug],
                "state": {
                    "data": {
                        "categories": [
                            {"name": "Mælk\r", "slug": "mlk-1"},
                            {"name": "Legetøj", "slug": "legetoj-2"},
                        ],
                    }
                },
            },
        ]
        return (
            '<script type="application/json">'
            + json.dumps({"queries": queries}, separators=(",", ":"))
            + "</script>"
        )

    assert wolt.menus(page(), slug) == {"Mælk": "mlk-1"}
    venue["city"] = "Silkeborg"
    with pytest.raises(ValueError, match="Wrong Wolt branch"):
        wolt.menus(page(), slug)
    areas = wolt.areas({"wolt-" + key for key in wolt.REGIONAL})
    for area in areas:
        assert Filters.model_validate({"area": area}).scope().area == area
        assert area in Filters.model_json_schema()["properties"]["area"]["enum"]
    assert set(areas["horsens"]["branches"]) == {
        "wolt-meny-horsens",
        "wolt-letkob-horsens",
    }
    with pytest.raises(ValidationError, match="Unknown area"):
        Filters.model_validate({"area": "not-an-area"})


def test_wolt_coop_visible_stock_and_area_scope(tmp_path):
    from sources.cache import save
    from sources.wolt import areas, attach, normalized

    partner = "brugsen-hom"
    raw = {
        "id": "b" * 24,
        "name": "Keld Hindbær Jordbær 1000ml - Blue Keld",
        "unit_info": "1 l",
        "barcode_gtin": "05707323511361",
        "price": 1595,
        "deposit": {"amount": 300},
        "unit_price": {"price": 1295, "base": 1, "unit": "litre"},
        "purchasable_balance": None,
        "should_display_purchasable_balance": False,
    }

    def get(**changes):
        return normalized(
            {**raw, **changes},
            partner,
            "2026-12-27",
            "https://wolt.com/",
            "Vand & sodavand",
        )

    row = get()
    assert row and row["price"] == 1295 and row["deposit"] == 300
    assert row["area"] == "ringsted" and row["store"] == "wolt-brugsen-hom"
    assert row["branch"] == "Brugsen Høm" and row["online"]
    assert not get(purchasable_balance=0)
    assert not get(should_display_purchasable_balance=True)
    assert not get(disabled_info={"value": "sold out"})
    assert not get(unit_price=None)
    raw.pop("purchasable_balance")
    assert not get()

    save(
        tmp_path / partner / "water-soda.json",
        [row, {**row, "area": "herning", "id": "wrong"}],
    )
    items, stores, dates = [], {"brugsen": "Brugsen"}, {}
    attach(items, stores, dates, "2026-12-27", tmp_path)
    assert items == [row] and stores[row["store"]] == "Brugsen Høm (Wolt)"
    assert areas(stores) == {
        "ringsted": {
            "name": "Ringsted",
            "branches": {"wolt-brugsen-hom": "Brugsen Høm"},
        }
    }
    items = []
    attach(items, {}, {}, "2026-12-29", tmp_path)
    assert not items


def test_direct_food_cards_separate_membership_and_confirm_rates():
    from sources.grocers import aar_rows, dkk, organic_rows

    day = "2026-12-27"
    sample = """<a class="js-product-item" href="/dagligvarer/mejeri/minimaelk" data-item-no="421647">
        <h2 class="product-list__title">Minimælk</h2>
        <div class="product-list__short-description">1 liter | Mælk fra gården</div>
        <div class="product-list__price" data-prop="PriceDetails.Price">
          <span itemprop="price">22</span> kr.<meta itemprop="priceCurrency" content="DKK"></div>
        <div class="product-list__price-pr-unit"><span itemprop="price">22</span> kr.<meta itemprop="priceCurrency" content="DKK">/l</div>
        <div class="product-list__price--member">Medlemspris
          <span itemprop="price">19,80</span> kr.<meta itemprop="priceCurrency" content="DKK"></div>
        <button data-action="addToBasket">Læg i kurv</button></a>"""
    regular, member = list(aar_rows(sample, day))
    assert regular["price"] == 2200 and regular["qty"] == 1000
    assert regular["online"] and not regular.get("member")
    assert (
        member["price"] == 1980 and member["member"] and member["id"] != regular["id"]
    )
    assert member["h"] == [["20261227", 1980]]
    assert not list(aar_rows(sample.replace("DKK", "EUR"), day))
    assert not list(aar_rows(sample.replace("<button", "<button disabled"), day))
    assert not list(aar_rows(sample.replace("/dagligvarer", "//not-a-shop"), day))
    assert not next(iter(aar_rows(sample.replace("1 liter", "2 liter"), day)))["qty"]
    assert dkk("1.299,50 DKK") == 129950 and not dkk("fra 29 DKK")

    shelf = """<div class="prodWrapper"><div class="bp_relatedproductsSavingBadge">10 %</div>
        <p class="prodName"><a href="/shop/ris-123p.html">Ris økologisk - 500 g</a></p>
        <p class="prodPrice">17,95 DKK</p><input name="AMOUNT" type="hidden" value="1"/>
        <input type="submit" value="Læg i indkøbsvogn"/></div>"""
    [product] = organic_rows(shelf, day)
    assert product["qty"] == 500 and product["price"] == 1795 and product["sale"]
    assert not list(organic_rows(shelf.replace("17,95", "Fra 17,95"), day))
    assert not list(organic_rows(shelf.replace('value="1"', 'value="2"'), day))


def test_community_sightings_are_an_independent_source(tmp_path):
    from sources.open_prices import clean, collect, for_code, read

    day = "2026-12-27"
    raw = {
        "id": 123,
        "type": "PRODUCT",
        "product_code": "5741000123676",
        "date": "2024-07-14",
        "currency": "DKK",
        "price": 16.95,
        "price_per": None,
        "price_is_discounted": False,
        "owner": "test_person",
        "proof_id": 1245,
        "location": {
            "type": "OSM",
            "osm_name": "Test",
            "osm_tag_key": "shop",
            "osm_address_country_code": "DK",
            "osm_lat": 56,
            "osm_display_name": "Test Street",
        },
    }
    row = clean(raw, day)
    assert row and row["price"] == 1695
    assert not clean({**raw, "date": "2029-01-01"}, day)
    assert not clean({**raw, "currency": "EUR"}, day)
    assert not clean({**raw, "product_code": "2000000000008"}, day)
    assert not clean({**raw, "price_per": "KILOGRAM"}, day)
    assert not clean(
        {**raw, "location": {**raw["location"], "osm_address_country_code": "DE"}}, day
    )
    first = {"page": 1, "pages": 1, "size": 100, "total": 1, "items": [raw]}
    collect(None, tmp_path, first)
    data = read(tmp_path)
    assert data["licence"] == "ODbL 1.0" and data["observations"] == [row]
    assert not any(
        word in str(data) for word in ("proof", "test_person", "Test Street", "osm_lat")
    )
    assert for_code("05741000123676", tmp_path)["observations"] == [row]
    assert not for_code("5060337502290", tmp_path)["observations"]


def test_community_validators_are_scoped_to_the_requested_product(
    tmp_path, monkeypatch
):
    from starlette.requests import Request

    from main import community_prices
    from sources import open_prices

    monkeypatch.setattr(open_prices, "CACHE", tmp_path)
    (tmp_path / open_prices.FILE).write_text('{"observations": []}')

    def request(etag=""):
        return Request({"type": "http", "headers": [(b"if-none-match", etag.encode())]})

    response = community_prices(request(), "5701205001582")
    validator = response.headers["ETag"]
    assert community_prices(request(validator), "05701205001582").status_code == 304
    assert community_prices(request(validator), "5741000123676").status_code == 200
    assert community_prices(request(validator)).status_code == 200


def test_spar_card_price_and_reliable_amounts(tmp_path):
    from pricing import cost
    from sources.cache import save
    from sources.spar import SHOP, attach, normalize, price

    stamp = "2026-12-27"
    sample = {
        "name": "Pepsi Max 24 Stk",
        "price": ["", "", "69,-"],
        "size": "792 CL",
        "link": "/produkter/pepsi-max-24-stk-5741000139769",
        "badge": "SKARP PRIS",
        "limit": "Max 4. af produktet pr. kunde pr. dag. Herefter er prisen 117,95 DKK pr. produkt",
    }
    item = normalize(sample, stamp)
    assert item
    assert (item["qty"], item["unit"], item["codes"]) == (7920, "ml", ["5741000139769"])
    assert item["sale"] and cost(item, 5) == 4 * 6900 + 11795
    assert price(["12", "05", "1205"]) == 1205 and price(["12", "5", "125"]) == 0
    assert normalize({**sample, "limit": "Max 1 dagligt"}, stamp) is None
    assert normalize({**sample, "badge": "Medlem"}, stamp) is None
    assert (
        normalize({**sample, "link": "/produkter/pepsi-5741000139768"}, stamp) is None
    )
    for size in ["50 LT", "25 LT", "1000 KG", "1 _", "25 CL - 50 CL"]:
        row = normalize({**sample, "size": size}, stamp)
        assert row and not row["qty"]
    bundle = normalize({**sample, "badge": "2 STK.", "deal": ["", "", "99,-"]}, stamp)
    assert bundle and cost(bundle, 3) == 9900 + 6900
    save(tmp_path / (SHOP + ".json"), [item])
    items, stores, dates, areas = (
        [],
        {},
        {},
        {"aarhus": {"name": "Aarhus", "branches": {"wolt-aarhus": "Åbyhøj"}}},
    )
    attach(items, stores, dates, areas, stamp, tmp_path)
    assert set(areas["aarhus"]["branches"]) == {"wolt-aarhus", SHOP}
    assert items == [item] and item["area"] == "aarhus" and item["online"]
    attach(items, stores, dates, areas, "2026-12-29", tmp_path)
    assert items == [item]


def test_canned_weight_requires_an_identified_pack_or_a_matching_unit_price():
    from math import inf

    from pricing import money_rate, units
    from products import enrich
    from query import parse
    from sources.nemlig import comparison_weight

    sample = {
        "price": 2395,
        "pricePerUnit": {"value": 9979, "unitType": "Weight"},
        "description": "430 g / 240 g / Paradiso",
    }
    evidence = comparison_weight(sample)
    assert evidence["qty"] == 240 and evidence["totalWeightG"] == 430
    assert units(evidence, 250, "g") == 2
    for override in [
        {"price": 2000},
        {"description": "240 g / 430 g / foo"},
        {"description": "350-400 g / 240 g / foo"},
        {"pricePerUnit": {"value": 9979, "unitType": "Pieces"}},
        {"pricePerUnit": {"value": 5570, "unitType": "Weight"}},
    ]:
        assert comparison_weight({**sample, **override}) == {}
    a = {
        "id": "x",
        "name": "Fine Aspargessnitter · 430 GR",
        "store": "meny",
        "codes": ["5707381011230"],
        "price": 2395,
        "qty": 430,
        "unit": "g",
    }
    b = {
        **a,
        "id": "y",
        "store": "rema1000",
        "qty": 240,
        "name": "Aspargessnitter · 240 GR. / PARADISO FINE",
    }
    c = {
        **a,
        "id": "z",
        "store": "spar",
        "name": "Aspargessnit M/H · 430 GR",
        "codes": ["7311041075838"],
    }
    different = {**a, "id": "d", "codes": [], "qty": 270}
    enrich([a, b, c, different])
    assert a["qty"] == b["qty"] == 240 and a["weightBasis"] == "drained"
    assert not a.get("sizeConflict") and round(money_rate(a)) == 9979
    assert units(a, 300, "g") == 2
    assert c["kind"] == "asparagus-tips" and c["weightBasis"] == "unknown"
    assert money_rate(c) == inf and units(c, 100, "g") is None
    assert different["qty"] == 270
    for name in (
        "aspargessnit",
        "asparges snit",
        "hvide aspargessnitter",
        "snittede hvide asparges på dåse",
    ):
        spec = parse(name)
        assert spec and spec.kinds == ("asparagus-tips",) and not spec.words


def test_nemlig_only_uses_the_canonical_product_barcode(monkeypatch, tmp_path):
    import httpx

    from sources import nemlig_codes as codes
    from sources.cache import save
    from sources.nemlig import PACE

    day = "2026-12-27"
    sku = "5003525"
    link = codes.product_url(sku)
    assert link == "https://www.nemlig.com/produkt/5003525"
    source = {
        "sku": sku,
        "@type": "Product",
        "url": link,
        "@id": link + "#product",
        "name": "Pepsi Max",
        "gtin": "5741000123676",
    }
    name = "Pepsi Max · 1,50 l / Pepsi"
    data = {
        "id": sku,
        "currency": "DKK",
        "title": "Pepsi Max",
        "description": "1,50 l / Pepsi",
    }

    def page(records):
        graph = json.dumps({"@graph": records})
        return f'<link rel="canonical" href="{link}"><script type="application/ld+json">{graph}</script><script id="ng-state" type="application/json">{json.dumps(data)}</script>'

    recommendation = {
        **source,
        "sku": "9999999",
        "gtin": "5707381011230",
        "@id": link + "#recommended",
    }
    bottle = {"name": "Emballage", "value": "PET flaske;Folie"}
    can = {"name": "Emballage", "value": "Dåse"}
    body = page(
        [
            {**recommendation, "additionalProperty": [can]},
            {**source, "additionalProperty": [bottle]},
        ]
    )
    assert codes.read_code(body, sku, name) == source["gtin"]
    assert codes.product_evidence(body, sku, name) == {
        "code": source["gtin"],
        "container": "bottle",
    }
    for fields in (
        [bottle, can],
        [bottle, {"name": "Emballage", "value": "Plast"}],
        [None],
    ):
        assert codes.product_evidence(
            page([{**source, "additionalProperty": fields}]), sku, name
        ) == {"code": source["gtin"]}
    assert codes.read_code(page([None, 42, source]), sku, name) == source["gtin"]
    assert codes.read_code(page(None), sku, name) is None
    assert (
        codes.read_code(page([source]).replace('"@graph":', '"@graph" '), sku, name)
        is None
    )
    assert codes.read_code(page([recommendation]), sku, name) is None
    assert codes.read_code(body, sku, name.replace("1,50", "0,50")) is None
    assert codes.read_code(body.replace(link, link + "1", 1), sku, name) is None
    assert (
        codes.read_code(page([source, {**source, "gtin": "5707381011230"}]), sku, name)
        is None
    )
    assert (
        codes.read_code(page([{**source, "gtin": "5741000123677"}]), sku, name) is None
    )
    calls = []

    def get(request):
        calls.append(str(request.url))
        return httpx.Response(200, text=body)

    path = tmp_path / "codes.json"
    old = {"store": "nemlig", "name": name, "id": "nemlig-" + sku, "codes": []}
    waits = []
    monkeypatch.setattr(codes.time, "sleep", waits.append)
    monkeypatch.setattr(codes.time, "time", lambda: 1000)
    save(tmp_path / "nemlig-throttle.json", {"next": 1000 + PACE})
    with httpx.Client(transport=httpx.MockTransport(get)) as c:
        for _ in range(3):
            codes.collect(c, [old], day, path)
    assert calls == [link] and len(waits) == 1 and waits[0] >= 10
    replacement = {**old, "name": name + " new"}
    codes.attach([replacement], day, path)
    assert replacement["codes"] == []
    codes.attach([old], "2027-04-04", path)
    assert old["codes"] == []
    codes.attach([old], day, path)
    assert old["codes"] == [source["gtin"]] and old["codeSource"] == "nemlig-product"
    assert old["container"] == "bottle" and old["containerSource"] == "nemlig-product"


def test_nemlig_product_reader_respects_backoff_and_budget(monkeypatch, tmp_path):
    import httpx
    import pytest

    from sources import nemlig_codes as codes
    from sources.cache import save

    day = "2026-12-27"
    calls = []

    def get(request):
        calls.append(request)
        return httpx.Response(429)

    path = tmp_path / "codes.json"
    old = {"store": "nemlig", "name": "Pepsi Max", "id": "nemlig-5003525", "codes": []}
    monkeypatch.setattr(codes.time, "sleep", lambda _s: None)
    with httpx.Client(transport=httpx.MockTransport(get)) as c:
        with pytest.raises(httpx.HTTPStatusError):
            codes.collect(c, [old], day, path)
        codes.collect(c, [old], day, path)
        save(path, {"day": day, "attempts": codes.LIMIT, "products": {}})
        codes.collect(c, [old], day, path)
    assert len(calls) == 1


def test_nemlig_focus_shelves_need_full_parent_links_and_shared_budget(
    tmp_path, monkeypatch
):
    import httpx

    from sources import nemlig

    def shelf(key, total):
        state = {
            "category-page-data:" + key: {
                "requestedCategory": {
                    "categoryPath": key.rsplit("/", 1)[-1],
                    "totalCount": total,
                    "items": [{}],
                }
            }
        }
        return '<script id="ng-state">' + json.dumps(state) + "</script>"

    label = "drikkevarer/oel"
    saved = tmp_path / "nemlig-drikkevarer--oel.html"
    links = "".join(
        f'<a href="/kategori/{label}/{s}">'
        for s in [
            "pilsner-og-lager",
            "moerk-brown-ale",
            "toej",
            "../../api",
            "pilsner-og-lager?sort=price",
        ]
    )
    saved.write_text(shelf(label, 30) + links)
    assert not nemlig.shelf_targets(tmp_path)
    saved.write_text(shelf(label, 76) + links)
    first = "/kategori/drikkevarer/oel/pilsner-og-lager"
    second = "/kategori/drikkevarer/oel/moerk-brown-ale"
    assert list(nemlig.shelf_targets(tmp_path).values()) == [first, second]
    seen = []

    def respond(request):
        seen.append(request.url.path)
        # A redirect or a broad landing page must never fill a second shelf.
        return httpx.Response(200, text=shelf(first.removeprefix("/kategori/"), 34))

    monkeypatch.setattr(nemlig.time, "sleep", lambda s: None)
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        nemlig.collect_shelves(client, tmp_path, limit=1)
        assert seen == [first]
        nemlig.collect_shelves(client, tmp_path)
        assert seen == [first, second]
        assert list(nemlig.shelf_targets(tmp_path).values()) == [second]


def test_nemlig_throttle_is_shared_by_shelves_and_product_labels(tmp_path, monkeypatch):
    import httpx
    import pytest

    import extra
    from sources import nemlig, nemlig_codes

    now = [nemlig.time.time()]
    seen = []

    def advance(seconds):
        now[0] += seconds

    def serve(request):
        seen.append((request.url.path, now[0]))
        if len(seen) == 1:
            return httpx.Response(
                200,
                text='<script id="ng-state">{"title":1}</script><a href="/kategori/drikkevarer">',
            )
        return httpx.Response(429, headers={"Retry-After": "200000"})

    monkeypatch.setattr(nemlig.time, "sleep", advance)
    monkeypatch.setattr(nemlig.time, "time", lambda: now[0])
    monkeypatch.setattr(extra, "DATA", tmp_path)
    with httpx.Client(transport=httpx.MockTransport(serve)) as client:
        with pytest.raises(httpx.HTTPStatusError):
            extra.collect_nemlig(client)
        assert [x[0] for x in seen] == ["/tilbud", "/kategori/drikkevarer"]
        assert seen[1][1] - seen[0][1] == pytest.approx(nemlig.PACE)
        (tmp_path / "nemlig-drikkevarer.html").write_text(
            '<a href="/kategori/drikkevarer/vand">'
        )
        assert nemlig.recent(tmp_path / "nemlig-tilbud.html")
        advance(48 * 3600 + 1)
        assert nemlig.paused(tmp_path)
        extra.collect_nemlig(client)
        nemlig.collect_shelves(client, tmp_path)
        nemlig_codes.collect(
            client,
            [{"store": "nemlig", "name": "Pepsi Max", "id": "nemlig-5003525"}],
            "2026-12-29",
            tmp_path / "codes.json",
        )
        assert len(seen) == 2
        advance(30000)
        assert not nemlig.paused(tmp_path)
        assert not nemlig.recent(tmp_path / "nemlig-tilbud.html")


def test_public_flyer_link_respects_viewer_crawl_rules(tmp_path, monkeypatch):
    import httpx

    from sources import leaflets

    calls = []

    def serve(request):
        calls.append(str(request.url))
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        return httpx.Response(
            200,
            text='<av-catalogue url="https://brugsen.dayli.se/ugen-1"></av-catalogue>',
        )

    monkeypatch.setattr(leaflets.time, "sleep", lambda _s: None)
    monkeypatch.setattr(leaflets, "CHAINS", {"brugsen": ("brugsen", "Brugsen")})
    with httpx.Client(transport=httpx.MockTransport(serve)) as client:
        for _ in range(2):
            leaflets.collect(client, tmp_path)
    assert calls == [
        leaflets.SITE + "brugsen/",
        "https://brugsen.dayli.se/robots.txt",
        leaflets.SITE + "brugsen/",
    ]
    assert not (tmp_path / "brugsen.json").exists()


def test_dagrofa_suspect_card_sizes_require_independent_evidence():
    from products import dagrofa_size, enrich
    from sources.spar import normalize

    card = {
        "name": "Red Bull Ice Edit",
        "size": "47,3 ML",
        "price": ["", "", "18,-"],
        "link": "/produkter/red-bull-ice-edit-9002490303426",
    }
    stamp = "2026-12-27"
    row = normalize(card, stamp)
    assert row and not row["qty"]
    other = {
        **row,
        "id": "fotex-1",
        "store": "fotex",
        "qty": 470,
        "unit": "ml",
        "name": "Red Bull The Ice Edition 473 ml",
    }
    enrich([row, other])
    assert (row["qty"], row["unit"], row["sizeSource"]) == (473, "ml", "gtin")
    assert other["qty"] == 473 and other["sizeSource"] == "label"
    for name, size in [
        ("Monster Mango Loco", "56,8 ML"),
        ("Kb Juleøl 6 X 0,33 Cl", "198 ST"),
        ("Vitamin Daily Lemonade", "500 CL"),
        ("Sbux Nn House Blend", "10 GR"),
    ]:
        item = normalize({**card, "name": name, "size": size}, stamp)
        assert item and not item["qty"] and item["unit"] == ""
    assert dagrofa_size("Ice Tea Fersken · 1,5 CL", 15, "ml") == (0, "")
    assert dagrofa_size("Ingefær Shot med juice", 60, "ml") == (60, "ml")
    assert dagrofa_size("Frugtfarve", 38, "ml") == (38, "ml")
    assert dagrofa_size("Tørgær", 10, "g") == (10, "g")
    assert dagrofa_size("Monster 8 pk.", 4000, "ml") == (4000, "ml")
    assert dagrofa_size("Underberg 3 Pak", 60, "ml") == (60, "ml")


def test_recovered_size_also_updates_search_category():
    from products import enrich

    a = {
        "id": "meny-5060751210832",
        "store": "meny",
        "codes": ["5060751210832"],
        "name": "Monster Mango Loco · 56,8 ML",
        "qty": 0,
        "unit": "",
    }
    b = {
        **a,
        "id": "fotex-1",
        "store": "fotex",
        "name": "Energidrik 568 ml",
        "qty": 568,
        "unit": "ml",
    }
    enrich([a, b])
    assert a["sizeSource"] == "gtin" and a["qty"] == 568
    assert a["kind"] == "monster" and "Mango" in a["flavour"]
    # The generic label supplies a category, never an inferred brand or flavour.
    assert b["kind"] == "energy" and "flavour" not in b and "family" not in b


def test_click_collect_branches_have_separate_ids_prices_and_areas(tmp_path):
    import json

    import pytest

    from sources.cache import save
    from sources.spar import attach, normalize, store_cards

    stamp = "2026-12-27"
    first = "minkobmand-rodovre-web"
    second = "spar-kastetvej-web"
    card = {
        "name": "Pepsi Max Pet",
        "size": "150 CL",
        "price": ["", "", "18,-"],
        "link": "/produkter/pepsi-max-pet-5741000123676",
    }
    a = normalize(card, stamp, first)
    b = normalize({**card, "price": ["17", "95", "1795"]}, stamp, second)
    assert a and b and a["id"] != b["id"] and a["codes"] == b["codes"]
    assert a["area"] == "kobenhavn" and b["area"] == "aalborg"
    assert a["link"].startswith("https://rodovre.minkobmand.dk/")
    assert a["price"] == 1800 and b["price"] == 1795
    with pytest.raises(ValueError, match="Wrong grocery branch"):
        store_cards(
            [json.dumps({"shop": first, "path": "/", "rows": [card]})],
            stamp,
            tmp_path,
            second,
        )
    save(tmp_path / (first + ".json"), [a, b])
    items, stores, dates, areas = [], {}, {}, {}
    attach(items, stores, dates, areas, stamp, tmp_path)
    assert items == [a] and list(stores) == [first]
    assert areas["kobenhavn"]["branches"][first] == "Min Købmand Rødovre · Klik & Hent"


def test_wolt_small_shop_uses_one_visible_menu_without_reloading_its_shelves(
    tmp_path, monkeypatch
):
    import json
    from datetime import UTC, datetime

    import httpx

    from sources import wolt

    location = "min-kobmand-slagelse"
    stock = {
        "id": "a" * 24,
        "name": "Pepsi Max 1,5 L",
        "unit_info": "1,5 l",
        "barcode_gtin": "05741000123676",
        "price": 2550,
        "deposit": {"amount": 300},
        "unit_price": {"price": 1500, "base": 1, "unit": "litre"},
        "purchasable_balance": 2,
    }
    unavailable = {**stock, "id": "b" * 24, "purchasable_balance": 0}
    unrelated = {**stock, "id": "c" * 24, "name": "Ukendt"}
    category = {
        "name": "Sodavand",
        "slug": "sodavand-1",
        "item_ids": [stock["id"], stock["id"], unavailable["id"], "d" * 24],
    }
    group = {"name": "Drikkevarer", "slug": "drikkevarer", "subcategories": [category]}
    data = {
        "categories": [group],
        "items": [stock, unavailable, unrelated],
        "loading_strategy": "full",
    }
    queries = [
        {
            "queryKey": ["venue", "static", location],
            "state": {
                "data": {
                    "venue": {
                        "slug": location,
                        "country": "DNK",
                        "currency": "DKK",
                        "city": "Slagelse",
                    }
                }
            },
        },
        {
            "queryKey": ["venue-assortment", "category-listing", location],
            "state": {
                "data": data,
                "dataUpdatedAt": datetime(2026, 12, 26, 23, 1, tzinfo=UTC).timestamp()
                * 1000,
            },
        },
    ]
    address = wolt.venue_path(location)

    def state():
        return (
            '<script type="application/json">'
            + json.dumps({"queries": queries})
            + "</script>"
        )

    calls = []

    def fetch(request):
        calls.append(request.url.path)
        return httpx.Response(
            200, text=state() + f'<a href="{address}/items/drikkevarer">Drikkevarer</a>'
        )

    monkeypatch.setattr(wolt.time, "sleep", lambda _s: None)
    with httpx.Client(transport=httpx.MockTransport(fetch)) as client:
        for _ in range(2):
            wolt.collect(client, tmp_path, locations=[location])
    assert calls == [address]
    (row,) = json.loads((tmp_path / location / "soda.json").read_bytes())
    assert row["sourceDay"] == "2026-12-27" and row["price"] == 2250
    assert (
        row["shelfLink"] and row["link"] == wolt.ORIGIN + address + "/items/drikkevarer"
    )
    assert row["id"].endswith(stock["id"])
    other = tmp_path / "unknown"
    wolt.menus(state(), location, folder=other)
    assert not other.exists()
    data["loading_strategy"] = "partial"
    wolt.menus(
        state() + f'<a href="{address}/items/drikkevarer">', location, folder=other
    )
    assert not other.exists()


def test_spirits_market_range_is_not_a_bottle_size():
    offer = {
        "id": 11458569,
        "chain": {"id": 93},
        "countryCode": "DK",
        "currency": "DKK",
        "startDate": "2026-12-27",
        "endDate": "2026-12-31",
        "brand": {"name": "Bacardi"},
        "productName": {"productName": "Rom"},
        "units": 1,
        "quantity": "1.500",
        "quantityType": "ltr.",
        "quantityUnitCode": "LTR",
        "price": "89.00",
    }
    row = weekly.parse(offer, "2026-12-27")
    assert row["name"] == "Bacardi Rom" and row["sizeConflict"]
    assert not row["qty"] and not row["unit"]
    assert weekly.parse(dict(offer, quantity="0.7"), "2026-12-27")["qty"] == 700


def test_daily_observations_preserve_gaps_and_revisions(tmp_path):
    from datetime import date

    from ledger import daily_observations

    path = tmp_path / "history.sqlite"

    def capture(day, price=1200, preview=False, **attrs):
        row = {
            "id": "milk",
            "qty": 1000,
            "unit": "ml",
            "codes": [],
            "name": "Milk",
            "price": price,
            "sourceDay": day,
            **attrs,
        }
        daily_observations([row], path, day, preview=preview)
        return row.get("dailyRuns")

    start = (date(2026, 1, 1) - date(1970, 1, 1)).days
    assert capture("2026-01-01") is None
    assert capture("2026-01-02") == [[start, start + 1, 1200]]
    capture("2026-01-02", 1100)
    capture("2026-01-03", 900, preview=True)
    capture("2026-01-04", 900, sourceDay="2026-01-02")
    assert capture("2026-01-05", 1100) == [
        [start, start, 1200],
        [start + 1, start + 1, 1100],
        [start + 4, start + 4, 1100],
    ]
    assert capture("2026-01-06", qty=500) is None
    assert capture("2026-06-01", qty=500) is None
