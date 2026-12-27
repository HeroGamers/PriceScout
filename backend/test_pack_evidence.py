"""A quoted DKK/litre or DKK/kg amount must corroborate an actual pack."""

from checks import parse_response
from pricing import money_rate, units
from products import enrich
from sources import supplement

DAY = "2026-12-27"
CODE = "5712873158317"


def source(**kwargs):
    return {
        "store": "Føtex",
        "price": 105,
        "old_price": 105,
        "name": "Pepsi Max",
        "brand": "Pepsi",
        "size": "0.33 liter",
        "unit": "13.26 kr/L.",
        "ean": CODE,
        "url": "https://www.foetex.dk/produkter/pepsi-max/72937/",
        "price_last_seen_at": DAY,
        "price_status": "observed",
        "img": None,
        **kwargs,
    }


def shelf(**kwargs):
    return {
        "id": "fotex-72937",
        "store": "fotex",
        "price": 10500,
        "name": "Pepsi MAX · Pepsi Max 7.92 liter · Pepsi Max",
        "qty": 7920,
        "unit": "ml",
        "codes": [],
        **kwargs,
    }


def test_pack_needs_matching_total_and_rate_or_explicit_label():
    row = shelf()
    supplement.attach(row, source(), "sku")
    enrich([row])
    assert row["codes"] == [CODE]
    assert (row["packSource"], row["pieces"], row["pieceSize"]) == ("sku-rate", 24, 330)
    assert row["deposit"] == 3600 and row["container"] == "bottle"
    assert units(row, 24, "bottle") == 1 and units(row, 24, "can") is None
    assert round(money_rate(row)) == 1326
    for other in (
        {"unit": None},
        {"unit": "13.25 kr/L."},
        {"unit": "13.26 kr/kg"},
        {"price": 25},
        {"name": "Sirup til opblanding"},
        {"size": "330 g"},
    ):
        row = shelf()
        supplement.attach(row, source(**other), "sku")
        assert not row["codes"] and "packSource" not in row
    for update in ({"sizeConflict": True}, {"qty": 3300}, {"name": "Pepsi MAX 12-pak"}):
        row = shelf(**update)
        supplement.attach(row, source(), "sku")
        assert not row["codes"] and "packSource" not in row
    row = shelf(name="Pepsi Max 24 x 33 cl")
    supplement.attach(row, source(unit=None), "sku")
    assert row["packSource"] == "sku-label" and row["packCount"] == 24
    row = shelf()
    supplement.attach(row, source(), "label")
    assert not row["codes"] and not row.get("possibleCodes")


def test_salling_weight_uses_full_grocery_pack_and_no_drink_count():
    row = shelf(
        name="Kinder Maxi King · Mælkesnack 3-pak 105 g", unit="g", qty=105, price=2200
    )
    entry = source(
        name="Mælkesnack",
        brand="Kinder",
        ean="5710405313487",
        unit="209.52 kr/Kg.",
        price=22,
        size="35 g",
    )
    supplement.attach(row, entry, "sku")
    enrich([row])
    assert row["codes"] == [entry["ean"]] and row["reportedUnitG"] == 35
    assert row["qty"] == 105 and row["packCount"] == 3 and "pieces" not in row
    assert round(money_rate(row)) == 20952


def test_scan_size_can_be_confirmed_by_previously_reviewed_or_independent_evidence():
    # The barcode API and the merged product API use different rate keys.
    def checked(**extra):
        raw = source(unit=None, unit_price="13,26 kr/L.", **extra)
        return parse_response({"stores": [raw]}, raw["ean"], DAY)[0]

    row = checked()
    assert row["qty"] == 7920 and row["deposit"] == 3600
    assert row["packSource"] == "gtin-rate"
    for extra in ({"ean": "5741000123676"}, {"name": "Pepsi Max Lime"}):
        row = checked(**extra)
        assert not row["qty"] and row["sizeConflict"] and not row.get("pieces")
        assert units(row, 1, "l") is None
    raw = source(ean="5741000123676")
    row = supplement.make_row(raw, DAY, "fotex", scan_code=raw["ean"])
    other = shelf(id="b", store="b", codes=[raw["ean"]])
    enrich([row, other])
    assert row and row["qty"] == 7920 and row["pieces"] == 24
    row = supplement.make_row(raw, DAY, "fotex", scan_code=raw["ean"])
    enrich([row, shelf(id="b", store="b", codes=[raw["ean"]], qty=1500)])
    assert row and row["sizeConflict"] and not row["qty"]


def test_rate_photo_review_requires_exact_sku_image_count_and_gtin():
    from products import SALLING_PACKS, valid_gtin

    code = "5741000176016"
    for key, entry in SALLING_PACKS.items():
        assert valid_gtin(key)
        assert entry["count"] >= 2 and entry["ml"] >= 100
        assert entry["source"].startswith(
            "https://digitalassets.sallinggroup.com/image/upload/"
        )
    raw = source(
        ean=code,
        brand="Faxe Kondi",
        name="Faxe Kondi",
        store="Bilka",
        url="https://www.bilkatogo.dk/produkt/faxe-kondi/110466/",
        price=49,
        unit="12.37 kr/L.",
        img=SALLING_PACKS[code]["source"],
    )

    def item(**overrides):
        data = {**raw, **overrides}
        return parse_response({"stores": [data]}, data["ean"], DAY)[0]

    drink = item()
    assert drink["qty"] == 3960 and drink["pieces"] == 12
    assert drink["packSource"] == "photo-rate" and drink["container"] == "bottle"
    assert drink["deposit"] == 1800 and drink["depositSource"] == "pant-rate"
    for change in (
        {"img": None},
        {"img": raw["img"] + "1"},
        {"url": raw["url"].replace("110466", "999999")},
        {"url": raw["url"].replace("www.bilkatogo.dk", "example.org")},
        {"ean": "5741000175903"},
        {"price": 98},
    ):
        unknown = item(**change)
        assert unknown["sizeConflict"] and not unknown["qty"]
        assert not unknown.get("deposit") and not unknown.get("pieces")


def partner(code="5741000235782", **kwargs):
    return shelf(
        **{
            "id": "wolt-item",
            "store": "wolt-kobenhavn",
            "source": "wolt",
            "name": "Faxe Kondi Pink Lemonade 0 kalorier 6-pak",
            "category": "Sodavand",
            "deposit": 600,
            "qty": 330,
            "codes": [code],
            **kwargs,
        }
    )


def test_wolt_can_size_needs_pack_count_total_and_matching_deposit():
    def carton(**changes):
        return shelf(
            **{
                "name": "Faxe Kondi Pink Lemonade 0 kalorier 6-Pack",
                "store": "wolt-letkob-horsens",
                "codes": ["5741000235782"],
                "qty": 1980,
                **changes,
            }
        )

    for reverse in [False, True]:
        first, second = partner(), carton()
        enrich([first, second] if reverse else [second, first])
        assert first["reportedMeasure"] == {"qty": 330, "unit": "ml"}
        assert first["sizeSource"] == "volume-gtin"
        for row in [first, second]:
            assert (row["qty"], row["pieces"], row["pieceSize"]) == (1980, 6, 330)
            assert not row.get("sizeConflict")
    for first, second in (
        (partner(), carton(name="Faxe Kondi Pink Lemonade")),
        (partner(), carton(qty=3000)),
        (partner(), carton(store="wolt-kobenhavn")),
        (partner(), carton(groupOffer=True)),
        (partner(), carton(codes=["5741000235782", CODE])),
        (partner(codes=["5741000235782", CODE]), carton()),
        (partner(deposit=800), carton()),
        (partner(name="Faxe Kondi Pink Lemonade 4-pak"), carton()),
    ):
        enrich([first, second])
        assert first["sizeConflict"] and not first["qty"] and not first.get("pieces")
        assert not second.get("sizeConflict") and not second.get("deposit")


def test_wolt_drink_weight_does_not_override_good_volume_or_leak_a_deposit():
    code = "9002490255152"
    for weight in [473, 565]:
        first = partner(
            code,
            name="Red Bull",
            category="Energidrikke",
            unit="g",
            qty=weight,
            deposit=100,
        )
        second = shelf(name="Red Bull 0.473 L", qty=473, codes=[code])
        enrich([first, second])
        assert first["reportedMeasure"] == {"qty": weight, "unit": "g"}
        assert not second.get("sizeConflict")
        if weight == 473:
            assert first["unit"] == "ml" and first["qty"] == 473
            assert second["deposit"] == 100
        else:
            assert (
                not first["qty"] and first["sizeConflict"] and not second.get("deposit")
            )

    # A grocery in a different aisle with its own packaging fee may use grams.
    food = partner(unit="g", qty=330, category="Middagsretter", name="Mad")
    enrich([food])
    assert food["qty"] == 330 and "reportedMeasure" not in food


def test_wolt_decimal_errors_only_on_reviewed_gtins_with_an_independent_volume():
    code = "3301591001238"
    for barcode, qty, corrected in [
        (code, 7500, True),
        (code, 3750, False),
        (CODE, 7500, False),
    ]:
        row = partner(barcode, name="Æble-/Hindbærbrus", qty=qty, deposit=100)
        second = shelf(name="Hindbærbrus", qty=750, codes=[barcode])
        enrich([row, second])
        assert row["qty"] == (750 if corrected else 0)
        assert not second.get("sizeConflict")
    row = partner(code, name="Æble-/Hindbærbrus", qty=7500, deposit=100)
    enrich([row])
    assert row["sizeConflict"] and not row["qty"]


def test_drained_weight_needs_a_matching_label_size_and_unique_barcode():
    from products import DRAINED_WEIGHTS, global_code

    def tin(**changes):
        return shelf(
            **{
                "name": "Amanda MSC YF Tun i vand",
                "codes": ["5705550826401"],
                "unit": "g",
                "qty": 150,
                "price": 1000,
                **changes,
            }
        )

    for code, label in DRAINED_WEIGHTS.items():
        assert global_code(code) == code and label["source"].startswith("https://")
        assert 0 < label["drained"] < label["total"]
    a, b, c = tin(), tin(qty=105), tin(qty=0, unit="")
    enrich([a, b, c])
    for row in [a, b, c]:
        assert row["weightBasis"] == "drained" and row["totalWeightG"] == 150
        assert units(row, 110, "g") == 2 and round(money_rate(row)) == 9524
    for row in (
        tin(codes=["5705550826401", CODE]),
        tin(name="Krabbekød"),
        tin(codes=[]),
    ):
        enrich([row])
        assert row["qty"] == 150 and not row.get("weightBasis")
    for row in (
        tin(qty=170),
        tin(name="Tun i vand 100/140"),
        tin(declaredWeights={"total": 150, "drained": 110}),
    ):
        enrich([row])
        assert row.get("sizeConflict") and not row["qty"]
    three = tin(name="Bonduelle majs 3-pak", qty=450, codes=["3083681127621"])
    enrich([three])
    assert three["qty"] == 420 and units(three, 421, "g") == 2


def test_explicit_wolt_jar_weights_never_use_the_glass_weight():
    from sources.wolt import label_weights

    label = "Brutto vægt: 670 gram. Nettovægt: 550 g\n\nDrænet vægt: 300 gram"
    for q in (300, 550):
        values = label_weights(label, q, "g")
        assert values == {"total": 550, "drained": 300}
        row = shelf(name="Drueagurker", unit="g", qty=q, declaredWeights=values)
        enrich([row])
        assert (
            row["qty"] == 300
            and row["weightBasis"] == "drained"
            and row["totalWeightG"] == 550
        )
    for text in [
        label * 2,
        "Netto vægt: 550g",
        label.replace("300", "600"),
        "Drænet yoghurt, 550g",
    ]:
        assert label_weights(text, 550, "g") is None
    assert label_weights(label, 670, "g") is None
    assert label_weights(label, 550, "ml") is None
