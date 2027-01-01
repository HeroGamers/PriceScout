import gzip
import json

import pytest
from pydantic import ValidationError

from market import Market, Scope
from planner import Basket, Batch, batch, quote_basket
from pricing import cost, units
from products import enrich
from snapshot import changes, lite, publish

GTIN = "5741000123676"
DAY = "2026-12-27"


def food(uid, name, price, qty, *, unit="ml", codes=(), **extra):
    return {
        "id": uid,
        "store": uid[0],
        "name": name,
        "qty": qty,
        "unit": unit,
        "price": price,
        "h": [["20261227", price]],
        "codes": list(codes),
        **extra,
    }


@pytest.fixture
def database():
    rows = [
        food(
            "a1", "Pepsi Max", 800, 1500, codes=[GTIN], limit=6, over=2053, deposit=300
        ),
        food("b1", "Pepsi Max", 1000, 1500, codes=["0" + GTIN], deposit=300),
        food("c1", "Pepsi Max", 600, 1500, possibleCodes=[GTIN]),
        food("d1", "Pepsi Max Lime", 400, 1500),
        food("d2", "Sodastream Pepsi Max Lime soda mix", 1200, 9000),
        food("c2", "Pepsi Max", 6000, 7920),
        food("e1", "Pepsi Max", 300, 1500, member=True),
        food("a2", "Hakket oksekød 8-12 %", 3600, 400, unit="g"),
        food(
            "b2",
            "Hakket oksekød 8-12 %",
            6000,
            950,
            unit="g",
            bundle={"count": 2, "price": 10500},
        ),
        food("c3", "Hakket oksekød 14-18 %", 2200, 400, unit="g"),
        food("d3", "Hakket oksekød og grønt 5 %", 1000, 800, unit="g"),
        food("a3", "Aspargessnitter", 1000, 250, unit="g"),
        food("b3", "Aspargessuppe", 750, 500),
        food("e2", "Aspargessnitter", 400, 250, unit="g", ends="2026-12-26"),
        food("d4", "Ost", 1000, 250, unit="g", sourceDay="2026-12-20"),
        food("d5", "Mælk", 1000, 1000, variants=True),
    ]
    coming = [
        food(
            "a4",
            "Pepsi Max",
            500,
            1500,
            starts="2026-12-28",
            ends="2026-12-30",
            sale=True,
            flyer=True,
            upcoming=True,
        )
    ]
    enrich(rows)
    enrich(coming)
    return {
        "day": DAY,
        "stores": {k: k.upper() for k in "abcde"},
        "dates": dict.fromkeys("abcde", DAY),
        "items": rows,
        "upcoming": coming,
    }


def test_same_seller_lead_requires_a_recent_and_suggested_code(database):
    shelf = food("b3", "Pepsi Max", 900, 1500, possibleCodes=[GTIN], sourceDay=DAY)
    enrich([shelf])
    database["items"].append(shelf)
    m = Market(database)
    selected = m.rows["a1"]
    groups = m.alternatives(selected)
    leads = m.price_leads(selected, groups)
    assert len(leads) == 1
    lead = leads[0]
    assert lead["id"] == "b3" and lead["barcode_listing_id"] == "b1"
    assert (lead["price"], lead["barcode_price"]) == (900, 1000)
    assert lead["codes"] == [] and [r["id"] for r in m.exact(selected)] == ["a1", "b1"]
    assert not m.price_leads(selected, m.alternatives(selected, Scope(("a",))))
    for different in [
        {"sourceDay": "2026-12-26"},
        {"possibleCodes": []},
        {"variants": True},
        {"price": 1100},
        {"member": True},
        {"pieces": 4},
        {"online": True},
        {"possibleCodes": [GTIN, "5060337502290"]},
        {"codes": ["5060337502290"]},
    ]:
        ref = dict(shelf, **different)
        wrong = {**groups, "name_and_size": [ref]}
        assert not m.price_leads(selected, wrong)


def test_flyer_limit_caps_a_unique_listing_only_through_the_offered_dates():
    from pricing import calendar_status, flyer_limits

    sku = food("a1", "Pepsi Max", 900, 1500, sourceDay=DAY)
    ad = food(
        "a2",
        "Faxe Kondi eller Pepsi Max",
        900,
        1500,
        flyer=True,
        limit=6,
        starts="2026-12-26",
        ends="2026-12-31",
    )
    enrich([sku, ad])
    item = sku.copy()
    flyer_limits([item, ad], DAY)
    assert item["limitEvidence"] == {"id": "a2", "through": "2026-12-31"}
    assert cost(item, 6) == 5400 and cost(item, 7) is None
    assert calendar_status(item, "2026-12-31") == "current"
    assert calendar_status(item, "2027-01-01") == "expired"
    for change in [
        {"store": "b"},
        {"qty": 500},
        {"price": 1000},
        {"family": "pepsi max lime"},
        {"member": True},
        {"limit": 2},
        {"sourceDay": "2026-12-20"},
    ]:
        other = dict(sku, **change)
        flyer_limits([other, ad], DAY)
        assert "limitEvidence" not in other
    flyer_limits([sku, dict(sku, id="a3"), ad], DAY)
    assert "limitEvidence" not in sku


def test_filter_and_identity(database):
    m = Market(database)
    assert m.render(m.rows["a1"])["store_name"] == database["stores"]["a"]
    assert [
        i["id"] for i in m.search("Pepsi Max 150 cl", sort="unit", flavour="Original")
    ] == ["c1", "a1", "b1"]
    assert m.search("pepsimax", scope=Scope(("e",))) == []
    assert [
        i["id"] for i in m.search("Pepsi Max", scope=Scope(("e",), member=True))
    ] == ["e1"]
    assert [i["id"] for i in m.search("pepsi max sodastream")] == ["d2"]
    assert [i["id"] for i in m.search(GTIN)] == ["a1", "b1", "c1"]
    assert [i["id"] for i in m.barcode(GTIN)] == ["a1", "b1"]
    assert [i["id"] for i in m.barcode(GTIN, possible=True)] == ["c1"]
    assert {
        k: [i["id"] for i in rows] for k, rows in m.alternatives(m.rows["a1"]).items()
    } == {
        "same_code": ["b1"],
        "name_and_size": ["c1"],
        "other_sizes": ["c2"],
        "pack_conflicts": [],
    }
    assert [i["id"] for i in m.search("asparges på dåse")] == ["a3"]
    assert [i["id"] for i in m.search("oksefars max 12 %", sort="unit")] == ["b2", "a2"]
    assert m.search("   ") == []
    assert m.search("1,5 l") == []


def test_schedule_boundaries_and_history(database):
    one = database["items"][0]
    one["h"] = [
        ["20261227", 800],
        ["20261226", 1800],
        ["20261222", 1600],
        ["20261221", 1500],
        ["20261128", 1200],
        ["20261127", 1000],
    ]
    m = Market(database)
    report = m.history(m.rows["a1"], 30)
    assert report["summary"] == {
        "count": 5,
        "low": 800,
        "high": 1800,
        "median": 1500,
        "q1": 1200,
        "q3": 1600,
        "position": "low",
    }
    assert report["changes"][-1]["day"] == "2026-11-28"
    assert m.search("pepsi max", upcoming=True) == database["upcoming"]
    assert "e2" not in m.rows
    assert "a4" in {i["id"] for i in Market(database, "2026-12-28").current}
    assert "a4" not in Market(database, "2026-12-31").rows


def test_grouped_search_only_combines_eligible_matching_offers(database):
    m = Market(database)
    a, b = m.rows["a1"], m.rows["b1"]
    group = m.grouped([b, a])
    assert len(group) == 1 and group[0]["id"] == "a1" and "pack_group" not in a
    assert group[0]["pack_group"] == {
        "listing_ids": ["a1", "b1"],
        "stores": ["a", "b"],
        "highest_price": 1000,
    }
    assert m.grouped([{**b, "price": 800, "online": True}, a])[0]["id"] == "a1"
    for fields in [
        {"qty": 500},
        {"unit": "g"},
        {"member": True},
        {"store": "a"},
        {"sizeConflict": True},
        {"codes": [GTIN, "5060337502290"]},
        {"localCodes": b["codes"]},
        {"variants": True},
        {"pieces": 2},
        {"upcoming": True},
        {"variableWeight": True},
        {"sourceDay": "2026-01-01"},
    ]:
        rows = [a, {**b, **fields}]
        assert m.grouped(rows) == rows, fields
    assert all(
        "pack_group" not in r
        for r in m.grouped(m.search("pepsi max", Scope(stores=("a",))))
    )


def test_same_barcode_with_unresolved_pack_stays_visible_but_never_substitutes(
    database,
):
    row = database["items"][1]
    row.update(qty=0, unit="", sizeConflict=True, rate=1, basis="ltr", price=1)
    m = Market(database)
    first = m.rows["a1"]
    assert m.render(row)["unit_price"] is None
    assert [i["id"] for i in m.exact(first)] == ["a1"]
    groups = m.alternatives(first)
    assert [i["id"] for i in groups["pack_conflicts"]] == ["b1"]
    assert groups["same_code"] == []
    for spec in ({"item_id": "a1"}, {"query": GTIN}):
        body = Basket.model_validate(
            {"stores": ["a", "b"], "lines": [{"id": "soda", **spec}]}
        )
        answer = quote_basket(m, body)
        assert answer["best"]["total"] == 800
        assert answer["best"]["stores"] == ["a"]


def test_per_store_estimates_are_counted_once_and_can_change_the_best_plan(database):
    basket = {
        "lines": [
            {
                "id": "beef",
                "query": "hakket oksekød",
                "amount": 800,
                "unit": "g",
                "max_fat_percent": 12,
            },
            {"id": "cola", "item_id": "a1", "amount": 2},
        ],
        "store_fees": {"a": 751, "b": 101, "e": 5000},
    }
    answer = quote_basket(Market(database), Basket.model_validate(basket))
    best = answer["best"]
    assert best["stores"] == ["b"] and best["store_fees"] == {"b": 101}
    assert best["subtotal"] == 8000 and best["total"] == 8101
    assert best["fee_total"] == 101 and best["with_known_deposit"] == 8701
    assert best["basket_path"] == "/#basket=1~b2,1~b1,2"
    assert answer["split"]["total"] == best["total"]
    assert answer["two_stores"]["total"] == 8452
    assert not answer["split_limited"]
    for fees in [
        {"a": -1},
        {"a": 1.5},
        {"a": "2"},
        {"a": True},
        {"a": 10_000_000},
        {"bad id": 3},
    ]:
        with pytest.raises(ValidationError):
            Basket.model_validate({**basket, "store_fees": fees})


def test_quote_consolidates_equal_prices_beyond_two_stores(database):
    rows = [
        food("a1", "Pepsi Max", 1200, 1500),
        food("b1", "Hakket oksekød", 4000, 400, unit="g"),
        food("c1", "Saltet smør", 800, 200, unit="g"),
        food("d1", "Løg", 1000, 1000, unit="g"),
        food("a2", "Løg", 1000, 1000, unit="g"),
    ]
    enrich(rows)
    m = Market({**database, "items": rows, "upcoming": []})
    request = Basket.model_validate(
        {
            "lines": [
                {"id": "drink", "item_id": "a1"},
                {"id": "beef", "item_id": "b1"},
                {"id": "butter", "item_id": "c1"},
                {"id": "onions", "query": "onions"},
            ]
        }
    )
    result = quote_basket(m, request)
    assert not result["single_store"] and not result["two_stores"]
    assert not result["split_limited"]
    assert result["best"]["total"] == 7000
    assert result["best"]["stores"] == ["a", "b", "c"]
    assert result["best"]["assignments"][-1]["id"] == "a2"


def test_split_with_fixed_costs_matches_exhaustive_small_baskets():
    from itertools import product
    from random import Random

    from planner import split_plan

    rng = Random(20261227)
    for trial in range(240):
        options = {}
        fees = {s: rng.randint(0, 7) * 100 if trial < 180 else 0 for s in "abcde"}
        for line in "1234":
            choices: dict[str, dict] = {}
            for seller in rng.sample(list(fees), rng.randint(1, 5)):
                p = rng.randint(1, 20 if trial < 120 else 5) * 50
                choices[seller] = {
                    "row": food(seller + line, line, p, 500),
                    "total": p,
                    "known_deposit": None,
                }
            options[line] = choices
        expected = min(
            (
                sum(
                    choices[s]["total"]
                    for choices, s in zip(options.values(), selected, strict=True)
                )
                + sum(fees[s] for s in set(selected)),
                len(set(selected)),
            )
            for selected in product(*options.values())
        )
        plan, limited = split_plan(options, fees)
        assert plan and (plan["total"], len(plan["stores"])) == expected and not limited
    plan, limited = split_plan(options, dict.fromkeys(fees, 500), budget=1)
    assert plan and limited


def test_split_skips_ties_that_cannot_reduce_the_number_of_stops():
    from planner import split_plan

    options = {
        line: {
            seller: {
                "row": food(seller + line, line, 500, 500),
                "total": 500,
                "known_deposit": None,
            }
            for seller in sellers
        }
        for line, sellers in [("1", "ab"), ("2", "cd"), ("3", "ef")]
    }
    plan, limited = split_plan(options, {}, budget=1)
    assert plan and len(plan["stores"]) == 3 and not limited


def test_pack_prices_and_complete_basket(database):
    m = Market(database)
    beef = {
        "id": "beef",
        "query": "hakket oksekød",
        "max_fat_percent": 12,
        "amount": 800,
        "unit": "g",
    }
    cola = {"id": "cola", "item_id": "a1", "amount": 2}
    request = Basket.model_validate({"lines": [beef, cola]})
    answer = quote_basket(m, request)
    assert answer["complete"] is True
    assert [p["total"] for p in answer["single_store"]] == [8000, 8800]
    assert answer["best"]["total"] == answer["two_stores"]["total"] == 7600
    assert answer["best"]["known_deposit"] == 600
    assert answer["best"]["stores"] == ["a", "b"]
    assert answer["best"]["basket_path"] == "/#basket=1~b2,1~a1,2"
    assert (
        quote_basket(m, request.model_copy(update={"max_stores": 1}))["best"]["total"]
        == 8000
    )
    assert cost(m.rows["a1"], 8) == 8906
    assert cost(m.rows["b2"], 3) == 16500
    assert units(m.rows["b2"], 0.95, "kg") == 1
    assert units(m.rows["b2"], 0.951, "kg") == 2
    assert (
        batch(m, Batch.model_validate({"lines": [{**cola, "amount": 8}]}))["lines"][0][
            "items"
        ][0]["id"]
        == "b1"
    )


def test_ambiguity_and_missing_lines(database):
    m = Market(database)
    lines = [
        {"id": "snit", "query": "snittet asparges", "amount": 2, "unit": "can"},
        {"id": "ukendt", "query": "findes ikke"},
        {"id": "ost", "query": "ost"},
        {"id": "maelk", "query": "mælk"},
        {"id": "billig", "item_id": "a1"},
    ]
    request = Basket.model_validate({"lines": lines})
    assert [r["status"] for r in batch(m, request)["lines"]] == [
        "ambiguous",
        "no_match",
        "stale",
        "ambiguous",
        "matched",
    ]
    result = quote_basket(m, request)
    assert not result["complete"] and result["best"] is None
    assert len(result["missing"]) == 4
    with pytest.raises(ValidationError):
        Basket.model_validate({"lines": [lines[0], lines[0]]})
    with pytest.raises(ValidationError):
        Basket.model_validate({"lines": [{**lines[0], "amount": 0.5}]})
    with pytest.raises(ValidationError):
        Basket.model_validate({"lines": [{**lines[0], "item_id": "b1"}]})


def test_price_age_uses_observations_across_a_stalled_publication(
    database, monkeypatch
):
    import main

    roast = food(
        "a1",
        "Flæskesteg",
        1590,
        1000,
        unit="g",
        codes=[GTIN],
        sourceDay="2026-12-24",
        h=[["20261201", 1590]],
    )
    database["items"] = [roast]
    request = Basket.model_validate({"lines": [{"id": "pork", "item_id": "a1"}]})
    for day, expected in (
        ("2026-12-27", "matched"),
        ("2026-12-28", "stale"),
        ("2026-12-31", "stale"),
        ("2027-01-01", "no_match"),
    ):
        # A new snapshot and a different source at this store can both be current.
        index = Market({**database, "day": day, "dates": {"a": day}}, day)
        assert batch(index, request)["lines"][0]["status"] == expected
        assert quote_basket(index, request)["complete"] == (expected == "matched")
        if expected == "no_match":
            assert not index.search("flæskesteg") and not index.barcode(GTIN)
            assert "a1" not in index.rows
            monkeypatch.setattr(main, "current", lambda index=index: index)
            link = main.last_seen("a1")
            assert link["status"] == "retired"
            assert link["listing"]["last_seen"] == "2026-12-24"
            assert "price" not in link["listing"]
        else:
            assert index.search("flæskesteg") == [roast]
            assert index.render(roast)["stale"] == (expected == "stale")
            assert index.history(roast, 0)["stale"] == (expected == "stale")
    # A new observation can confirm the identical price without a history change.
    again = Market({**database, "items": [dict(roast, sourceDay=day)]}, day)
    assert again.search("flæskesteg")[0]["id"] == "a1"
    assert quote_basket(again, request)["best"]["total"] == 1590
    assert roast["sourceDay"] == "2026-12-24" and roast["h"] == [["20261201", 1590]]


def test_age_and_ad_windows_are_independent(database):
    old = food("a1", "Ribbenssteg", 3990, 1000, unit="g", sourceDay="2026-12-01")
    offer = dict(old, id="a2", starts="2026-12-21", ends=DAY, limit=2, member=True)
    database["items"] = [
        old,
        offer,
        dict(offer, id="a3", ends="2099-12-31"),
        dict(offer, id="a4", limitEvidence={"through": "2026-12-26"}),
        dict(
            old,
            id="a5",
            future=[
                {
                    "day": "2026-12-28",
                    "price": 3190,
                    "terms": {"ends": "2026-12-29", "limit": 1},
                }
            ],
        ),
    ]
    database["upcoming"] = [
        dict(offer, id="a6", starts="2026-12-28", ends="2026-12-29")
    ]
    today = Market(database)
    assert list(today.rows) == ["a2", "a6"]
    assert not today.stale(offer) and today.rows["a2"]["limit"] == 2
    assert today.upcoming[0]["id"] == "a6"
    assert today.aged_out == {("a", "a"): 3}
    tomorrow = Market(database, "2026-12-28")
    assert list(tomorrow.rows) == ["a5", "a6"]
    assert tomorrow.rows["a5"]["price"] == 3190 and tomorrow.rows["a5"]["limit"] == 1
    assert not Market(database, "2026-12-30").rows


def test_old_cheaper_match_cannot_displace_fresh_evidence(database):
    old, fresh = database["items"][:2]
    old["sourceDay"] = "2026-12-21"
    ad = dict(old, id="ad", codes=[], groupOffer=True, flyer=True, starts=DAY, ends=DAY)
    database["items"] = [old, fresh, ad]
    index = Market(database)
    assert index.barcode(GTIN) == index.exact(old) == [fresh, old]
    assert index.search("pepsi max") == [ad, fresh, old]


def test_same_product_cannot_double_dip(database):
    m = Market(database)
    request = Basket.model_validate(
        {
            "stores": ["a"],
            "lines": [
                {"id": "a", "item_id": "a1", "amount": 4},
                {"id": "b", "query": GTIN, "amount": 4},
            ],
        }
    )
    assert quote_basket(m, request)["best"] is None


def test_snapshot_pair(tmp_path, database):
    path = tmp_path / "test.gz"
    publish(path, database)
    assert lite(path) != path
    raw = json.loads(gzip.decompress(lite(path).read_bytes()))
    assert [changes(i) for i in raw["items"]] == [i["h"] for i in database["items"]]
    old = lite(path)
    old.rename(tmp_path / "older.gz")
    assert lite(path) == path


def test_exact_pack_plans(database):
    import packs

    drinks = [
        food("a11", "Monster Ultra White", 1000, 500, deposit=100),
        food("a12", "Monster Ultra White 8 x 500 ml", 7900, 4000, deposit=800),
        food("a13", "Monster Ultra White 4 x 500 ml", 3900, 2000, limit=1),
        food("a14", "Monster Ultra White 8 x 500 ml", 700, 4000, variants=True),
        food("a15", "Monster Ultra White 8 x 500 ml", 500, 4000, member=True),
        food("a16", "Monster Ultra White Mega 8 x 500 ml", 300, 4000),
        food(
            "a17",
            "Monster Ultra White 8 x 500 ml",
            290,
            4000,
            groupOffer=True,
            variants=True,
            flyer=True,
            starts="2026-12-01",
            ends="2026-12-31",
        ),
        food(
            "b11", "Monster Ultra White", 1200, 500, bundle={"count": 4, "price": 4000}
        ),
        food(
            "b12", "Monster Ultra White 8 x 500 ml", 500, 4000, sourceDay="2026-12-10"
        ),
    ]
    enrich(drinks)
    market = Market({**database, "items": drinks})
    result = packs.comparison(market, drinks[0], 9, Scope())
    assert result
    assert result["product_path"] == "/?item=a11&pieces=9"
    assert result["flyers_check_variant"] == []
    assert [p["total"] for p in result["plans"]] == [8900, 9000, 9200]
    best = result["plans"][0]
    assert [v["item_id"] for v in best["parts"]] == ["a12", "a11"]
    assert best["basket_path"] == "/#basket=1~a12,1~a11,1"
    assert best["deposit"] == 900 and result["plans"][-1]["deposit"] is None
    member = packs.comparison(market, drinks[0], 8, Scope(member=True))
    assert member and member["plans"][0]["total"] == 500
    assert [r["id"] for r in member["flyers_check_variant"]] == ["a17"]
    assert not packs.comparison(market, drinks[0], 8, Scope(stores=("b",)))[
        "flyers_check_variant"
    ]
    assert packs.comparison(market, database["items"][0], 3, Scope()) is None


def test_local_prices_are_opt_in_and_cannot_mix_across_cities(database):
    rows = [
        food("a1", "Pepsi Max", 800, 1500, codes=[GTIN]),
        food("b1", "Pepsi Max", 400, 1500, codes=[GTIN], area="aarhus", online=True),
        food("c1", "Pepsi Max", 550, 1500, codes=[GTIN], area="odense", online=True),
        food("c2", "Rugbrød", 1500, 500, unit="g", area="odense", online=True),
    ]
    enrich(rows)
    market = Market({**database, "items": rows, "upcoming": []})
    assert [i["price"] for i in market.barcode(GTIN)] == [800]
    assert [i["price"] for i in market.search("Pepsi Max", Scope(area="odense"))] == [
        550,
        800,
    ]
    assert [
        i["price"]
        for i in market.search("Pepsi Max", Scope(area="aarhus", channel="online"))
    ] == [400]
    request = {
        "lines": [
            {"id": "soda", "query": "Pepsi Max"},
            {"id": "bread", "query": "Rugbrød"},
        ]
    }
    assert not quote_basket(
        market, Basket.model_validate({**request, "area": "aarhus"})
    )["complete"]
    eligible = quote_basket(
        market, Basket.model_validate({**request, "area": "odense"})
    )
    assert eligible["best"]["total"] == 2050


def test_expired_share_links_do_not_reappear_in_quotes(database, tmp_path):
    import references

    snapshot = tmp_path / "test.gz"
    labels = tmp_path / "retired.sqlite"
    publish(snapshot, database)
    market = Market(database)
    assert not market.rows.get("e2") and market.expired["e2"]["ends"] == "2026-12-26"
    current = {x["id"] for x in database["items"] if x["id"] != "a1"}
    references.remember_missing(snapshot, labels, current, DAY)
    record = references.retired(labels, "a1", "2027-01-21")
    assert (
        record
        and record["codes"] == [GTIN]
        and record["seller"] == "A"
        and "price" not in record
    )
    assert references.retired(labels, "b1", DAY) is None
    assert references.retired(labels, "a1", "2027-08-03") is None
    assert references.retired(labels, "invalid", DAY) is None


def test_shared_product_origin_only_uses_a_private_interface(tmp_path):
    from references import share_origin

    config = tmp_path / "phone-ip"
    assert share_origin(config) is None
    for value in ("192.168.0.4", "172.19.2.8", "10.1.1.3"):
        config.write_text(value + "\n")
        assert share_origin(config) == f"http://{value}:8767"
    for value in (
        "",
        "127.0.0.1",
        "127.0.0.1/24",
        "8.8.8.8",
        "169.254.10.1",
        "localhost",
        "192.168.1.2:5173",
        "192.168.1.2@other.test",
    ):
        config.write_text(value)
        assert share_origin(config) is None


def test_scheduled_quantity_prices_respect_caps_and_available_pack_size(database):
    import timing

    database["items"][0]["future"] = [
        {
            "day": "2027-01-02",
            "price": 2053,
            "terms": {
                "ends": "2027-01-16",
                "limit": None,
                "over": 0,
                "sale": False,
                "deposit": 300,
            },
        },
        {
            "day": "2027-01-20",
            "price": 300,
            "terms": {"limit": 5, "over": 0, "ends": "2027-01-26"},
        },
        {"day": "2027-02-01", "price": 200, "terms": {}},
    ]
    m = Market(database)
    a = m.rows["a1"]
    result = timing.compare(m, a, Scope(), 8, [])
    assert [(i["item_id"], i["total"]) for i in result["now"]] == [
        ("b1", 8000),
        ("a1", 8906),
    ]
    assert result["now"][1]["packs_over_limit"] == 2
    assert result["now"][1]["deposit"] == 2400
    assert result["first_lower"] is None
    assert len(result["announced"]) == 1
    change = result["announced"][0]
    assert (
        change["total"] == 16424
        and change["change_from_same_listing"] == 7518
        and change["change_from_cheapest_now"] == 9624
    )
    fewer = timing.compare(m, a, Scope(), 3, [])
    assert fewer["first_lower"]["starts"] == "2027-01-20"
    assert fewer["first_lower"]["total"] == 900
    assert not timing.compare(m, a, Scope(("b",)), 8, [])["announced"]
    assert timing.compare(m, m.rows["b2"], Scope(), 3, [])["now"][0]["total"] == 16500
    assert not timing.compare(m, m.rows["d4"], Scope(), 1, [])["now"]
    assert not timing.compare(m, m.rows["d5"], Scope(), 1, [])["now"]


def test_same_barcode_split_respects_caps_fees_and_eligibility(database):
    import timing

    m = Market(database)
    a = m.rows["a1"]
    b = m.rows["b1"]
    split = timing.compare(m, a, Scope(), 8, [])["two_stores"]
    assert split["total"] == split["subtotal"] == 6800
    assert split["savings_vs_single"] == 1200
    assert split["deposit"] == 2400 and split["with_deposit"] == 9200
    assert split["basket_path"] == "/#basket=1~a1,6~b1,2"
    assert [(r["item_id"], r["packs"], r["total"]) for r in split["lines"]] == [
        ("a1", 6, 4800),
        ("b1", 2, 2000),
    ]
    assert timing.compare(m, a, Scope(("b",)), 8, [])["two_stores"] is None
    assert timing.compare(m, a, Scope(), 6, [])["two_stores"] is None
    fees = {"a": 300, "b": 400}
    with_fees = timing.compare(m, a, Scope(), 8, [], fees)
    assert with_fees["now"][0]["total"] == 8400
    assert with_fees["two_stores"]["fee_total"] == 700
    assert with_fees["two_stores"]["total"] == 7500
    assert with_fees["two_stores"]["savings_vs_single"] == 900
    assert timing.compare(m, a, Scope(), 8, [], {"a": 1200})["two_stores"] is None
    a.pop("over")
    b["limit"] = 2
    b.pop("deposit")
    capped = timing.compare(m, a, Scope(), 8, [])
    assert not capped["now"] and capped["two_stores"]["total"] == 6800
    assert (
        capped["two_stores"]["deposit"]
        is capped["two_stores"]["savings_vs_single"]
        is None
    )
    assert not timing.compare(m, a, Scope(), 9, [])["two_stores"]
    b["store"] = "a"
    assert not timing.compare(m, a, Scope(), 8, [])["two_stores"]


def test_split_requires_shared_global_code_and_can_combine_bundle_and_single():
    from timing import two_stores

    a = food(
        "a", "Pepsi Max", 1000, 1500, codes=[GTIN], bundle={"count": 3, "price": 1800}
    )
    b = food("b", "Pepsi Max", 800, 1500, codes=[GTIN])
    assert two_stores(a, [a, b], 4, {}, 2800)["total"] == 2600
    assert not two_stores(a, [a, b], 3, {}, 1800)
    assert not two_stores(a, [a, {**b, "qty": 500}], 4, {}, 2800)
    assert not two_stores(a, [a, {**b, "localCodes": [GTIN]}], 4, {}, 2800)
    # Each pair shares a different code. No one barcode confirms all three.
    c = "5741000119037"
    d = "5060337508445"
    assert not two_stores(
        {**a, "codes": [c, d]},
        [{**a, "codes": [c, GTIN]}, {**b, "codes": [d, GTIN]}],
        4,
        {},
        2800,
    )


def test_announced_lower_requires_a_confirmed_comparable_earlier_price(database):
    import timing

    database["upcoming"].extend(
        [
            food(
                "e4",
                "Pepsi Max",
                550,
                1500,
                codes=[GTIN],
                upcoming=True,
                starts="2026-12-29",
                ends="2026-12-31",
                member=True,
            ),
            food(
                "d7",
                "Pepsi Max",
                650,
                1500,
                codes=[GTIN],
                upcoming=True,
                starts="2026-12-30",
                ends="2026-12-31",
            ),
            food(
                "c7",
                "Pepsi Max",
                150,
                1500,
                codes=[GTIN],
                upcoming=True,
                starts="2026-12-28",
                ends="2026-12-31",
                groupOffer=True,
            ),
        ]
    )
    m = Market(database)
    a = m.rows["a1"]
    upcoming = m.alternatives(a, Scope(member=True), upcoming=True)["same_code"]
    assert len(upcoming) == 3
    standard = timing.compare(m, a, Scope(), 2, upcoming)
    assert standard["first_lower"]["item_id"] == "d7"
    assert standard["first_lower"]["change_from_cheapest_now"] == -300
    assert standard["first_lower"]["change_from_same_listing"] is None
    assert (
        timing.compare(m, a, Scope(member=True), 1, upcoming)["first_lower"]["item_id"]
        == "e4"
    )
    assert timing.compare(m, a, Scope(("d",)), 1, upcoming)["first_lower"] is None


def test_basket_link_rejects_malformed_or_oversized_orders():
    from references import basket_path

    assert basket_path([("store-product_1", 999)]) == "/#basket=1~store-product_1,999"
    assert basket_path([]) is None
    assert basket_path([("a", 1), ("a", 1)]) is None
    for qty in (0, -1, True, 1.5, "2", 1000):
        assert basket_path([("a", qty)]) is None
    for name in (
        "_",
        "0\n",
        "a /",
        "a~foo",
        "a,#",
        "constructor",
        "toString",
        "__proto__",
        "a" * 89,
    ):
        assert basket_path([(name, 1)]) is None
    assert basket_path([(f"x{i}", 1) for i in range(50)])
    assert basket_path([(f"x{i}", 1) for i in range(51)]) is None
    assert basket_path([(f"x{i}" + "a" * 60, 1) for i in range(40)]) is None


def test_basket_historical_observations_require_complete_dates_and_same_pack(database):
    by_id = {i["id"]: i for i in database["items"]}
    by_id["a1"]["h"] = [["20261225", 800], ["20261221", 1100], ["20261127", 100]]
    by_id["b1"]["h"] = [["20261226", 1000], ["20261222", 600], ["20261221", 600]]
    by_id["c1"]["h"] = [["20261226", 50]]  # Possible barcode only.
    by_id["a2"]["h"] = [["20261226", 3600], ["20261221", 4100]]
    by_id["a2"]["legacyHistory"] = [["20261225", 50]]
    m = Market(database)
    req = {
        "lines": [
            {"id": "soda", "item_id": "a1", "amount": 2},
            {"id": "meat", "item_id": "a2"},
        ],
        "store_fees": {"a": 1050},
        "max_stores": 1,
    }
    assert "history" not in quote_basket(m, Basket.model_validate(req))
    result = quote_basket(m, Basket.model_validate(req | {"history_days": 30}))
    series = result["history"]
    assert series["start"] == "2026-11-28" and series["end"] == DAY
    assert series["current_subtotal"] == 5200 and result["best"]["total"] == 6250
    chosen = series["chosen"]
    assert chosen["independent_low"]["total"] == 5200
    assert chosen["same_day_low"]["total"] == 6300
    assert chosen["shared_days"] == 1 and chosen["same_day_low"]["day"] == "2026-12-21"
    combined = series["same_code"]
    assert combined["shared_days"] == 2
    assert combined["independent_low"]["total"] == 4800
    assert combined["independent_low"]["lines"][0]["day"] == "2026-12-22"
    assert combined["same_day_low"]["total"] == 5300
    assert combined["same_day_low"]["lines"][0] == {
        "line": "soda",
        "item_id": "b1",
        "store": "b",
        "price": 600,
        "packs": 2,
        "total": 1200,
        "day": "2026-12-21",
    }
    assert (
        quote_basket(m, Basket.model_validate(req | {"history_days": 60}))["history"][
            "chosen"
        ]["independent_low"]["total"]
        == 3800
    )
    assert (
        quote_basket(
            m, Basket.model_validate(req | {"stores": ["a"], "history_days": 30})
        )["history"]["same_code"]
        == chosen
    )
    with pytest.raises(ValidationError):
        Basket.model_validate(req | {"history_days": 0})


def test_basket_history_disjoint_stale_missing_and_tied_dates(database):
    by_id = {i["id"]: i for i in database["items"]}
    by_id["a1"]["h"] = [["20261219", 800]]
    by_id["b1"]["h"] = [["20261227", 800], ["20261219", 800]]
    by_id["a2"]["h"] = [["20261227", 3600]]

    def series():
        return quote_basket(
            Market(database),
            Basket(
                lines=[{"id": "x", "item_id": "a1"}, {"id": "y", "item_id": "a2"}],
                history_days=120,
            ),
        )["history"]

    first = series()
    assert first["chosen"]["same_day_low"] is None and not first["chosen"]["missing"]
    assert first["same_code"]["same_day_low"]["day"] == "2026-12-27"
    by_id["a2"]["h"].append(["20261219", 3600])
    assert series()["same_code"]["same_day_low"]["day"] == "2026-12-27"
    by_id["b1"]["sourceDay"] = "2026-12-12"
    assert series()["same_code"]["shared_days"] == 1
    by_id["a2"]["h"] = []
    partial = series()["chosen"]
    assert partial == {
        "missing": ["y"],
        "independent_low": None,
        "same_day_low": None,
        "shared_days": 0,
    }


def test_caffeine_claim_on_an_incompatible_gtin_is_searchable_but_not_substituted(
    database,
):
    code = "57095967"
    coke = food("a0", "Coca-Cola Zero 1,5 l", 1800, 1500, codes=[code])
    uncertain = food(
        "b0",
        "Zero Koffeinfri 1500 ml - Coca-Cola",
        1000,
        1500,
        codes=["000000" + code],
        deposit=300,
    )
    enrich([coke, uncertain])
    assert uncertain["variantConflict"] == "caffeine"
    assert not coke.get("deposit") and not coke.get("variantConflict")
    m = Market({**database, "items": [coke, uncertain]})
    assert len(m.grouped(m.search(code))) == 2
    assert [r["id"] for r in m.exact(coke)] == ["a0"]
    assert m.alternatives(coke)["pack_conflicts"] == [uncertain]
    for spec in ({"item_id": "a0"}, {"query": code}):
        body = Basket.model_validate({"lines": [{"id": "soda", **spec}]})
        assert quote_basket(m, body)["best"]["total"] == 1800
    body = Basket.model_validate({"lines": [{"id": "soda", "item_id": "b0"}]})
    assert quote_basket(m, body)["best"] is None


def test_search_member_count_is_scoped_before_pagination(monkeypatch, database):
    import main

    index = Market(database)
    monkeypatch.setattr(main, "current", lambda: index)
    for grouped in (False, True):
        params = main.SearchOptions(q="Pepsi Max", limit=1, group_by_pack=grouped)
        result = main.search(params)
        assert result["hidden_member_count"] == 1 and not result["items"][0].get(
            "member"
        )
        assert (
            main.search(params.model_copy(update={"member": True}))[
                "hidden_member_count"
            ]
            == 0
        )
        assert (
            main.search(params.model_copy(update={"stores": ["a"]}))[
                "hidden_member_count"
            ]
            == 0
        )
        members = main.search(params.model_copy(update={"stores": ["e"]}))
        assert members["total"] == 0 and members["hidden_member_count"] == 1


def test_best_search_breaks_relevance_ties_by_unit_then_pack_price(database):
    database["items"] = [
        food("a1", "Acme", 2000, 1000),
        food("a2", "Acme", 1000, 500),
        food("b1", "Acme", 7900, 4000),
        food("a3", "Acme", 100, 0),
        food("a8", "Mix acme orange", 50, 500),
    ]
    market = Market(database)

    def ids(sort="best", scope=None):
        return [r["id"] for r in market.search("acme", scope or Scope(), sort=sort)]

    assert ids() == ["b1", "a2", "a1", "a3", "a8"]
    assert ids(scope=Scope(("a",))) == ["a2", "a1", "a3", "a8"]
    assert ids("price") == ["a8", "a3", "a2", "a1", "b1"]
    assert ids("unit") == ["a8", "b1", "a2", "a1", "a3"]
