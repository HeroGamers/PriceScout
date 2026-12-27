import pytest
from fastapi import HTTPException

import main
import product_groups
from market import Market, Scope
from test_market import DAY, food

CODE = "088004023492"


def catalogue():
    shelf = food("a1", "Fireball", 16900, 700, codes=[CODE])
    online = food("b1", "Fireball whisky", 12900, 700, codes=["00" + CODE], online=True)
    deal = food(
        "a2",
        "Fireball Whisky · 0,7 ltr",
        12900,
        700,
        flyer=True,
        groupOffer=True,
        starts=DAY,
        ends="2026-12-31",
    )
    broad = food(
        "a3",
        "Spiritusmarked · Fireball eller Bacardi",
        12900,
        0,
        flyer=True,
        variants=True,
        starts="2026-12-26",
        ends="2026-12-31",
    )
    future = food(
        "c1",
        "Fireball",
        10600,
        700,
        codes=[CODE],
        starts="2026-12-29",
        ends="2026-12-31",
        upcoming=True,
    )
    rows = [shelf, online, deal, broad]
    product_groups.assign(rows + [future])
    return Market(
        {
            "items": rows,
            "upcoming": [future],
            "stores": {"a": "A", "b": "B", "c": "C"},
            "dates": dict.fromkeys("abc", DAY),
            "day": DAY,
        }
    )


def test_consolidated_prices_keep_identity_filters_and_history(monkeypatch):
    market = catalogue()
    monkeypatch.setattr(main, "current", lambda: market)
    options = main.SearchOptions(q="Fireball", group_by_product=True)
    result = main.search(options)
    assert result["total"] == 1 and result["listing_total"] == 4
    (row,) = result["items"]
    assert row["price"] == 12900
    group = row["product_group"]
    assert set(group["stores"]) == {"a", "b"}
    assert group["upcoming_saving"]["saving"] == 2300
    assert group["upcoming_saving"]["day"] == "2026-12-29"
    assert market.rows["a2"]["codes"] == []
    assert [r["id"] for r in market.barcode(CODE)] == ["b1", "a1"]
    assert not market.rows["a3"].get("productKey")
    assert len(market.search("Fireball Cinnamon")) == 3
    assert len(market.search("Bacardi")) == 1
    filtered = main.search(options.model_copy(update={"stores": ["a"]}))["items"][0]
    assert (
        filtered["id"] == "a2" and filtered["product_group"]["upcoming_saving"] is None
    )
    data = main.product(row["productKey"], main.HistoryOptions())
    assert len(data["series"]) == 2 and len(data["items"]) == 3
    assert (
        len(
            main.product(row["productKey"], main.HistoryOptions(stores=["b"]))["series"]
        )
        == 1
    )
    with pytest.raises(HTTPException):
        main.search(options.model_copy(update={"q": CODE}))


def test_keep_uncertain_and_other_packs_separate():
    a = food("a", "Fireball", 14500, 700, codes=[CODE])
    for extra in (
        {"qty": 1000},
        {"codes": [CODE, "5741000123676"]},
        {"codes": []},
        {"localCodes": [CODE]},
        {"pieces": 2},
        {"variants": True},
        {"sizeConflict": True},
        {"strengthConflict": True},
        {"variableWeight": True},
        {"fromPrice": True},
    ):
        row = {**a, **extra}
        assert product_groups.candidate(row) is None
    for extra in (
        {"qty": 0},
        {"variants": True},
        {"name": "Fireball Whisky Mini"},
        {"name": "Fireball Whisky · 0,7 ltr", "unit": "g"},
    ):
        row = {**a, "codes": [], "flyer": True, "name": "Fireball Whisky", **extra}
        assert product_groups.candidate(row) is None
    a["abv"] = 33
    b = {**a, "id": "b", "abv": 21}
    product_groups.assign([a, b])
    assert not a.get("productKey") and not b.get("productKey")


def test_savings_need_an_eligible_announced_drop_below_best():
    first = food("a", "A", 12900, 700)
    row = food(
        "b",
        "B",
        16900,
        700,
        future=[
            {"day": "2026-12-29", "price": 10600, "terms": {"sale": True}},
            {"day": "2026-12-28", "price": 8000, "terms": {"member": True}},
            {"day": "2026-12-27", "price": 100},
            {"day": "2026-12-30", "price": 50},
        ],
    )
    assert product_groups.saving([row, first], [], Scope(), DAY)["saving"] == 2300
    assert (
        product_groups.saving([row, first], [], Scope(member=True), DAY)["saving"]
        == 4900
    )
    assert (
        product_groups.saving([row, {**first, "price": 9999}], [], Scope(), DAY) is None
    )


def test_metric_keys_survive_changes_in_retailer_coverage():
    row = food("a", "Pack", 100, 1500, codes=["5741000123676"])
    product_groups.assign([row])
    second = {**row, "id": "b", "qty": 1500.0}
    assert row["productKey"] == product_groups.candidate(second)[0]


def test_named_flyers_need_unique_same_pack_and_reviewed_brand():
    bottle = food("a1", "Smirnoff Vodka · 70 cl", 13789, 700, codes=["05734455006014"])
    flyer = food(
        "b1", "SMIRNOFF vodka · 0,7 ltr", 7500, 700, flyer=True, groupOffer=True
    )
    for extra in (
        {"qty": 500},
        {"variants": True},
        {"machineRead": True},
        {"pieces": 2},
        {"name": "Smirnoff Vodka · fl. var."},
        {"name": "Smirnoff Vodka Lime"},
    ):
        other = {**flyer, **extra}
        product_groups.assign([bottle, other])
        assert not other.get("productKey")
    product_groups.assign([bottle, {**bottle, "codes": ["5741000123676"]}, flyer])
    assert not flyer.get("productKey")
    product_groups.assign([bottle, flyer])
    assert flyer["nameMatch"] and flyer["productKey"] == bottle["productKey"]
    assert not flyer["codes"]


def test_prior_lows_exclude_today_ads_and_missing_dates():
    rows = [
        food(
            "a1",
            "Vodka",
            100,
            700,
            h=[["20261227", 100], ["20261127", 500], ["20261126", 300]],
        ),
        food("b1", "Vodka", 500, 700, h=[["20261226", 500], ["20261127", 600]]),
        food("c1", "Vodka", 200, 700, h=[["20261226", 200]], flyer=True),
    ]
    month, two, *_ = product_groups.prior_lows(rows, DAY)
    assert month == {
        "days": 30,
        "price": 500,
        "day": "2026-12-26",
        "store": "b",
        "listing_id": "b1",
        "observed_dates": 2,
    }
    assert two["price"] == 300
    assert product_groups.prior_lows([], DAY) == []


def test_reversed_spirit_name_links_only_in_same_store():
    attrs = {"kind": "spirits", "form": "Vodka", "family": "kryznikox vodka"}
    local = food("a1", "Kryznikox · Vodka", 7295, 700, **attrs)
    barcode = food(
        "a2",
        "Kryznikox Vodka · 70 cl",
        7295,
        700,
        codes=["5712871199176"],
        source="madpris",
        **attrs,
    )
    for diff in (
        {"store": "b"},
        {"qty": 500},
        {"name": "Kryznikox · Vodka Lime"},
        {"abv": 40},
        {"member": True},
        {"price": 9999},
    ):
        other = {**local, **diff}
        product_groups.assign([other, barcode])
        assert not other.get("productKey")
    product_groups.assign([local, barcode])
    assert local["storeMatch"] == barcode["id"]
    assert local["productKey"] == barcode["productKey"] and not local["codes"]


def test_raastoff_spellings_group_only_named_70cl_offers(monkeypatch):
    from products import enrich

    code = "5706844515322"
    rows = [
        food(
            "a1",
            "Råstoff · Salty Caramel 70 cl · Shots m. saltkaramel",
            13900,
            700,
            codes=[code],
        ),
        food("b1", "Råstoff Salty Caramel Shots · 0,7 ltr", 9995, 700, flyer=True),
        food("c1", "Råstoff Salty Caramel Shots · 0,7 ltr", 9999, 700, flyer=True),
        food("d1", "Råstoff Salty Caramel Shots · 1 ltr", 14900, 1000, flyer=True),
        food("e1", "Råstoff Pure Liquorice", 11900, 700, flyer=True),
    ]
    enrich(rows)
    product_groups.assign(rows)
    market = Market(
        {
            "items": rows,
            "stores": {k: k for k in "abcde"},
            "dates": dict.fromkeys("abcde", DAY),
            "day": DAY,
        }
    )
    monkeypatch.setattr(main, "current", lambda: market)
    for brand in ("Råstoff", "RAASTOFF", "rastoff"):
        result = main.search(
            main.SearchOptions(
                q=brand + " salty", stores=["a", "b", "c"], group_by_product=True
            )
        )
        (item,) = result["items"]
        assert item["price"] == 9995 and item["product_group"]["stores"] == [
            "b",
            "c",
            "a",
        ]
        assert item["product_group"]["path"] == "/?produkt=05706844515322-700ml-1"
        assert len(market.search(brand)) == 5
    assert not rows[3].get("productKey") and not rows[4].get("productKey")
    assert [r["id"] for r in market.barcode(code)] == ["a1"]


def test_supported_codes_only_affect_comparisons():
    code = "5010677013147"
    netto = food("n1", "Bacardi · Hvid rom", 7500, 700, possibleCodes=[code])
    rema = food(
        "r1",
        "Carta blanca rom 37,5% · 70 CL. / BACARDI",
        7900,
        700,
        codes=["5010677014205", code],
        kind="spirits",
        abv=37.5,
    )
    flyer = food("a2", "Bacardi Carta Blanca Rom · 0,7 ltr", 7500, 700, flyer=True)
    spiced = food("b2", "Bacardi Spiced Rom", 7900, 700, flyer=True)
    other = [
        dict(netto, possibleCodes=[]),
        dict(rema, codes=[code, "123"]),
        dict(netto, name="Bacardi Spiced"),
        dict(flyer, variants=True),
        dict(flyer, qty=1500),
    ]
    shelf = food("n2", "Bacardi Hvid rom · 70 cl", 14000, 700, codes=[code])
    peer = food("f2", "Bacardi Carta Blanca", 8900, 700, codes=[code])
    product_groups.assign([netto, rema, shelf, peer, flyer, spiced, *other])
    assert (
        netto["productKey"]
        == rema["productKey"]
        == flyer["productKey"]
        == "05010677013147-700ml-1"
    )
    assert spiced["productKey"] != flyer["productKey"]
    assert not any(row.get("productKey") for row in other)
    assert not netto["codes"] and len(rema["codes"]) == 2


def test_unreviewed_brand_needs_independent_unambiguous_evidence():
    code, extra = "5741000123676", "5712871199176"
    peer = food("b1", "Example Plain", 1800, 500, codes=[code])
    local = food("a1", "Example Plain · 50 cl", 1700, 500, codes=[code])
    suggested = food("a2", "Example · Plain", 1500, 500, possibleCodes=[code])
    multi = food("c1", "Plain · 50 CL. / EXAMPLE", 1400, 500, codes=[extra, code])
    for rows in (
        [peer, suggested],
        [local, suggested],
        [peer, multi, dict(local, codes=[extra])],
    ):
        product_groups.assign(rows)
        assert not suggested.get("productKey") and not multi.get("productKey")
    regular = dict(suggested, kind="beer")
    product_groups.assign([regular, local, dict(peer, kind="beer-free")])
    assert not regular.get("productKey")
    other = [
        dict(multi, qty=300),
        dict(multi, variants=True),
        dict(suggested, packCount=2),
        dict(suggested, name="Example · Lime"),
    ]
    product_groups.assign([peer, local, suggested, multi, *other])
    assert multi["productKey"] == suggested["productKey"] == peer["productKey"]
    assert suggested["nameMatch"] and multi["nameMatch"]
    assert not any(r.get("productKey") for r in other)


def test_same_produce_ad_with_organic_tag_in_different_fields():
    from market import distinct

    ad = food(
        "a1",
        "Coop økologiske æbler · 1 kg",
        1600,
        1000,
        unit="g",
        kind="apple",
        flyer=True,
        groupOffer=True,
        source="one",
        starts=DAY,
        ends="2026-12-31",
    )
    other = dict(
        ad,
        id="a2",
        source="two",
        name="Coop Æbler · 1 kg / Økologisk",
        starts="2026-12-26",
    )
    for diff in (
        {"limit": 1},
        {"name": "Coop Æbler"},
        {"name": "Coop Gala Æbler · Økologisk"},
        {"qty": 800},
        {"upcoming": True},
        {"store": "b"},
    ):
        rows = [ad.copy(), dict(other, **diff)]
        product_groups.assign(rows)
        assert len(distinct(rows)) == 2
    product_groups.assign([ad, other])
    assert distinct([ad, other]) == [ad]
    assert not ad.get("productKey")
