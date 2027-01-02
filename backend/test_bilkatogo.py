"""Direct product evidence on the same BilkaToGo card as the price."""

import json
import subprocess
import time

import pytest

import insights
import main
from market import Market, Scope
from planner import Filters
from sources import bilkatogo, supplement
from test_market import DAY, GTIN, food

OTHER = "5741000119037"
IMAGE = (
    "https://digitalassets.sallinggroup.com/image/upload/w_690/t_DigitalAiLogo/bottle"
)


def hit(**changes):
    return {
        "objectID": "123",
        "name": "Pepsi Max",
        "brand": "Pepsi",
        "netcontent": "1.5 l",
        "storeData": {
            "a": {
                "inStock": True,
                "price": 800,
                "offerMax": 12,
                "offerDescription": "Skarp pris",
                "unitsOfMeasureShowPrice": 533,
            }
        },
        "infos": [
            {"code": "related", "items": [{"title": "EAN", "value": OTHER}]},
            {
                "code": "product_details",
                "items": [
                    {"title": "PID", "value": "123"},
                    {"title": "Artikel", "value": OTHER},
                    {"title": "EAN", "value": GTIN},
                ],
            },
        ],
        "images": [IMAGE],
        **changes,
    }


def read(tmp_path, *hits, rows=None):
    path = tmp_path / "live.json"
    path.write_text(json.dumps({"day": DAY, "pages": [{"hits": hits}]}))
    rows = [] if rows is None else rows
    stock = bilkatogo.attach(rows, {}, {}, DAY, path)
    bilkatogo.apply_stock(rows, stock, {})
    return rows


def availability(*flags):
    return {
        str(number): dict(hit()["storeData"]["a"], inStock=flag)
        for number, flag in enumerate(flags)
    }


def test_sold_out_overrides_older_price_even_when_campaign_is_unsupported(tmp_path):
    row = food(
        "bilkatogo-123",
        "Pepsi Max",
        500,
        1500,
        codes=[GTIN],
        store="bilkatogo",
        sale=True,
        sourceDay="2026-12-26",
    )
    other_store = dict(row, store="bilka", id="bilka-123")
    other_pack = dict(row, id="bilkatogo-456", codes=[OTHER])
    card = hit(storeData=availability(False, False), cpOffer=True)
    assert read(tmp_path, card, card, rows=[row, other_store, other_pack]) == [
        other_store,
        other_pack,
    ]


def test_sold_out_sku_does_not_withdraw_a_second_listing_for_the_same_pack():
    row = food("bilkatogo-123", "Pepsi Max", 800, 1500, codes=[GTIN], store="bilkatogo")
    other = dict(row, id="bilkatogo-456")
    items = [row, other]
    missing = {}
    fact = bilkatogo.Stock(DAY, 0, 18, GTIN.zfill(14))
    bilkatogo.apply_stock(items, {row["id"]: fact}, missing)
    assert items == [other]
    assert missing == {row["id"]: DAY}


@pytest.mark.parametrize(
    "stores",
    [
        {},
        None,
        [],
        {"a": None},
        {"a": {"inStock": False}, "b": {}},
        availability(False, 0),
        availability(False, None),
        availability("false"),
    ],
)
def test_unknown_stock_is_not_a_sellout(tmp_path, stores):
    row = food("bilkatogo-123", "Pepsi Max", 1200, 1500, store="bilkatogo")
    assert read(tmp_path, hit(storeData=stores), rows=[row]) == [row]
    assert "stock" not in row and row["price"] == 1200


def test_stock_is_independent_of_price_terms_and_freshness(tmp_path):
    card = hit(storeData=availability(True, False, True))
    card["storeData"]["1"]["price"] = 500
    (row,) = read(tmp_path, card)
    assert row["price"] == 800 and row["limit"] == 12
    assert row["stock"] == {"day": DAY, "inStock": 2, "checked": 3}

    unavailable = hit(storeData=availability(False, False))
    assert read(tmp_path, unavailable, card) == read(tmp_path, card, unavailable)
    records = bilkatogo.stock_records({"day": DAY, "pages": [{"hits": [unavailable]}]})
    for candidate in (dict(row, sourceDay="2026-12-28"), dict(row, codes=[OTHER])):
        missing = {}
        items = [candidate]
        bilkatogo.apply_stock(items, records, missing)
        assert items == [candidate] and not missing


def test_missing_sku_can_return_from_secondary_feed_only_if_not_sold_out(tmp_path):
    def price(sku, ean, **changes):
        return {
            "group": 123,
            "store": "Bilka",
            "url": f"https://www.bilkatogo.dk/produkt/bleskiver/{sku}/",
            "ean": ean,
            "name": "Æbleskiver",
            "size": "500 g",
            "price": 5,
            "old_price": 25,
            "price_status": "observed",
            "price_last_seen_at": "2026-12-26",
            **changes,
        }

    secondary = [
        price(123, GTIN),
        price(456, OTHER),
        price(101, "5060337502290", old_price=None),
        price(111, GTIN, valid_to="2026-12-25"),
        price(112, GTIN, url="https://other.invalid/112/"),
    ]
    (tmp_path / "salling-0.json").write_text(json.dumps(secondary))
    assert supplement.bilkatogo_candidates(DAY, set(), tmp_path) == [
        "123",
        "456",
        "101",
    ]
    assert supplement.bilkatogo_candidates(DAY, {"123"}, tmp_path) == ["456", "101"]
    hits = [
        hit(storeData={"1655": {"inStock": False}, "2": {"inStock": False}}),
        hit(objectID="456", infos=[], storeData=availability(False, True)),
    ]
    path = tmp_path / bilkatogo.STOCK.name
    path.write_text(json.dumps({"day": DAY, "pages": [{"hits": hits}]}))
    items = []
    records = bilkatogo.attach(items, {}, {}, DAY, tmp_path / "absent.json")
    assert not items  # A stock-only page never supplies a price.
    supplement.attach_salling(items, DAY, tmp_path)
    assert len(items) == 3
    sold_out = {}
    bilkatogo.apply_stock(items, records, sold_out)
    assert sold_out == {"bilkatogo-123": DAY, "bilkatogo-ean-0" + GTIN: DAY}
    partial, unknown = items
    assert partial["id"] == "bilkatogo-456" and partial["price"] == 500
    assert partial["sourceDay"] == "2026-12-26" and partial["h"] == [["20261226", 500]]
    assert partial["stock"] == {"day": DAY, "inStock": 1, "checked": 2}
    assert partial["sale"] and insights.can_feature(partial, DAY)
    assert not insights.can_feature(partial, "2026-12-29")
    assert "stock" not in unknown and not insights.can_feature(unknown, DAY)
    assert not bilkatogo.cached("2026-12-29", path)
    assert not bilkatogo.cached("2026-12-26", path)

    for row in items:
        row["h"].extend([[f"202612{d}", 2500] for d in range(25, 19, -1)])
    index = Market(
        {
            "day": DAY,
            "items": items,
            "stores": {"bilkatogo": "BilkaToGo"},
            "dates": {"bilkatogo": DAY},
            "soldOut": sold_out,
        }
    )
    assert not index.barcode(GTIN)
    assert len(index.search("Æbleskiver", Scope())) == 2
    (deal,) = insights.deals(index, Scope(), "", "", 90, 15, 5, 0)["items"]
    assert deal["item"]["id"] == partial["id"]
    assert deal["item"]["stock"] == partial["stock"]


def test_stock_requests_use_bounded_public_ids_and_reuse_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(bilkatogo.shutil, "which", lambda _: "chromium")
    requests = []
    path = tmp_path / bilkatogo.STOCK.name

    def run(args, **kwargs):
        paths = json.loads(args[-1])
        requests.append(paths)
        pages = [
            {"path": p, "hits": [hit(objectID=p[0], infos=[])] if i == 0 else []}
            for i, p in enumerate(paths)
        ]
        return subprocess.CompletedProcess(
            args, 0, "\n".join(map(json.dumps, pages)).encode()
        )

    monkeypatch.setattr(bilkatogo.subprocess, "run", run)
    skus = ["1", "1", "../123", "æbleskiver", "1,2", "0" * 14, *map(str, range(1, 999))]
    bilkatogo.collect_stock(DAY, skus, path)
    bilkatogo.collect_stock(DAY, skus, path)
    (lists,) = requests
    assert len(lists) == 20 and all(len(p) == 36 for p in lists)
    assert [sku for p in lists for sku in p] == list(map(str, range(1, 721)))
    assert list(bilkatogo.stock_records(bilkatogo.cached(DAY, path))) == ["bilkatogo-1"]


def test_stock_refusal_pauses_category_pass_too(tmp_path, monkeypatch):
    monkeypatch.setattr(bilkatogo.shutil, "which", lambda _: "chromium")
    until = int(time.time()) + 3 * 86400
    monkeypatch.setattr(
        bilkatogo.subprocess,
        "run",
        lambda args, **kw: subprocess.CompletedProcess(
            args, 2, b"", str(until).encode()
        ),
    )
    with pytest.raises(ValueError, match="paused"):
        bilkatogo.collect_stock(DAY, ["123"], tmp_path / bilkatogo.STOCK.name)
    cache = tmp_path / bilkatogo.CACHE.name
    assert float(cache.with_suffix(".pause").read_text()) >= until
    with pytest.raises(ValueError, match="cooling down"):
        bilkatogo.collect(None, DAY, cache)


def test_direct_details_stay_with_the_original_price_and_pack(tmp_path, monkeypatch):
    row = food(
        "bilkatogo-123",
        "Pepsi · Pepsi Max 1.5 l · Pepsi Max",
        2053,
        1500,
        store="bilkatogo",
        h=[["20261226", 2053]],
        deposit=300,
    )
    assert read(tmp_path, hit(), hit(), rows=[row]) == [row]
    assert row["codes"] == [GTIN]
    assert row["codeSource"] == "bilkatogo-product" and row["codeObserved"] == DAY
    assert row["image"] == IMAGE and row["source"] == "bilkatogo-live"
    assert row["online"] and row["sale"] and row["limit"] == 12
    assert row["sourceDay"] == DAY and row["deposit"] == 300
    assert row["h"] == [["20261227", 800], ["20261226", 2053]]
    assert "infos" not in row and "images" not in row
    index = Market(
        {
            "day": DAY,
            "dates": {"bilkatogo": DAY},
            "stores": {"bilkatogo": "BilkaToGo"},
            "items": [row],
        }
    )
    monkeypatch.setattr(main, "current", lambda: index)
    (result,) = main.barcode(GTIN, Filters())["items"]
    assert result["id"] == "bilkatogo-123" and result["channel"] == "online"
    assert result["codeSource"] == "bilkatogo-product" and result["image"] == IMAGE
    assert not main.barcode(GTIN, Filters(channel="store"))["items"]
    assert not main.barcode(OTHER, Filters())["items"]


@pytest.mark.parametrize(
    "values",
    [
        [],
        [GTIN[:-1] + "9"],
        [int(GTIN)],
        ["259804"],
        ["2000000000008"],
        [GTIN, OTHER],
        [GTIN, None],
    ],
)
def test_only_one_unrestricted_explicit_ean(tmp_path, values):
    product = hit()
    product["infos"][1]["items"] = [{"title": "EAN", "value": v} for v in values]
    (row,) = read(tmp_path, product)
    assert not row["codes"] and "codeSource" not in row
    assert row["image"] == IMAGE and row["price"] == 800


def test_details_must_identify_the_same_product(tmp_path):
    duplicate = hit()
    duplicate["infos"][1]["items"].append({"title": "EAN", "value": "0" + GTIN})
    assert bilkatogo.product_ean(duplicate) == GTIN
    for product in (
        hit(objectID="456"),
        hit(infos=None),
        hit(infos=[{"code": "product_details", "items": None}]),
    ):
        (row,) = read(tmp_path, product)
        assert row["codes"] == [] and row["price"] == 800


@pytest.mark.parametrize(
    "images",
    [
        None,
        [],
        IMAGE,
        [None],
        [IMAGE + "?a=1"],
        [IMAGE.replace(".com", ".com.evil")],
        ["https://imageproxy.wolt.com/assets/a"],
        [IMAGE + "/../other"],
    ],
)
def test_primary_image_must_pass_salling_thumbnail_rules(tmp_path, images):
    (row,) = read(tmp_path, hit(images=images))
    assert "image" not in row and row["codes"] == [GTIN]


def test_no_metadata_for_a_different_variant_or_an_ineligible_price(tmp_path):
    assert not read(tmp_path, hit(cpOffer=True), hit(storeData={}))
    for name, qty, codes in (
        ("Pepsi Max Lime", 1500, []),
        ("Pepsi Max · Pepsi Max Lime 1.5 l · Pepsi Max Lime", 1500, []),
        ("Pepsi Max · Lime 1.5 l", 1500, []),
        ("Pepsi Max · Limited edition 1.5 l", 1500, []),
        ("Pepsi Max", 500, []),
        ("Pepsi Max", 1500, [OTHER]),
    ):
        row = food("bilkatogo-123", name, 1100, qty, store="bilkatogo", codes=codes)
        read(tmp_path, hit(), rows=[row])
        assert row["codes"] == codes and "image" not in row and row["price"] == 1100
    butter = food(
        "bilkatogo-123", "Brand A · Saltet smør", 1600, 200, unit="g", store="bilkatogo"
    )
    assert not bilkatogo.matches_product(
        hit(brand="Brand B", name="Saltet smør"), butter, GTIN
    )


@pytest.mark.parametrize(
    ("name", "details", "expected"),
    [
        ("Coca Cola", "Original Taste 7.92 liter", True),
        ("Coca Cola Zero", "Sugar 24-pak 7.92 liter", True),
        ("Coca Cola Zero", "Coca Cola Zero 7.92 liter", True),
        ("Coca Cola Zero", "12 x 66 cl", False),
        ("Coca Cola Zero", "Zero Lime 7.92 liter", False),
        ("Coca Cola", "Zero Sugar 7.92 liter", False),
        ("Coca Cola", "Limited edition 7.92 liter", False),
        ("Coca Cola", "Classic 0.5 liter", False),
    ],
)
def test_leading_name_needs_compatible_pack_details(name, details, expected):
    row = food("bilkatogo-123", f"{name} · {details}", 8000, 7920, store="bilkatogo")
    card = hit(name=name, brand="Coca Cola", netcontent="24 x 0.33 liter")
    assert bilkatogo.matches_product(card, row, None) is expected


def test_secondary_details_can_still_fill_independent_gaps(tmp_path):
    secondary = {
        "url": "https://www.bilkatogo.dk/produkt/pepsi-max/123/",
        "ean": GTIN,
        "size": "1.5 l",
        "price": 8,
        "name": "Pepsi Max",
        "img": IMAGE + "-old",
    }
    (no_image,) = read(tmp_path, hit(images=[]))
    (no_code,) = read(tmp_path, hit(infos=[]))
    for row in (no_image, no_code):
        supplement.attach(row, secondary, "sku")
        assert row["codes"] == [GTIN]
    assert (
        no_image["image"] == secondary["img"]
        and no_image["codeSource"] == "bilkatogo-product"
    )
    assert no_code["image"] == IMAGE and no_code["codeSource"] == "madpris-sku"


@pytest.mark.parametrize("secondary_code", [GTIN, "0" + GTIN, OTHER])
def test_direct_ean_and_photo_survive_secondary_join(tmp_path, secondary_code):
    (row,) = read(tmp_path, hit())
    entry = {
        "store": "Bilka",
        "url": "https://www.bilkatogo.dk/produkt/pepsi-max/123/",
        "ean": secondary_code,
        "name": "Pepsi Max",
        "brand": "Pepsi",
        "size": "1.5 l",
        "price": 12,
        "price_status": "observed",
        "price_last_seen_at": DAY,
        "img": IMAGE + "-old",
        "category": "Drikke",
    }
    (tmp_path / "salling-0.json").write_text(json.dumps([entry]))
    supplement.attach_salling([row], DAY, tmp_path)
    assert row["codes"] == [GTIN] and row["codeSource"] == "bilkatogo-product"
    assert row["price"] == 800 and row["image"] == IMAGE
    if secondary_code == OTHER:
        assert "otherObservation" not in row and "link" not in row
    else:
        assert row["otherObservation"]["price"] == 1200
        assert row["link"] == entry["url"] and row["category"] == "Drikke"
