"""Direct product evidence on the same BilkaToGo card as the price."""

import json

import pytest

import main
from market import Market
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
    bilkatogo.attach(rows, {}, {}, DAY, path)
    return rows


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
