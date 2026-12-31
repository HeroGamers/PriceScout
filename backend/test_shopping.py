import json
from datetime import date

import httpx
import pytest
from pydantic import ValidationError

import insights
import labels
from market import Market, Scope
from shopping import Shopping, plan_shopping
from sources.food_labels import fetch

DAY = "2026-12-28"
NEXT = "2026-12-29"
END = "2026-12-31"
CODE = "5741000123676"


def row(uid, price, **extra):
    return {
        "id": uid,
        "store": uid[0],
        "name": uid,
        "codes": [],
        "qty": 500,
        "unit": "g",
        "price": price,
        **extra,
    }


def market(*items):
    return Market(
        {
            "day": DAY,
            "stores": {"a": "Alpha", "b": "Beta"},
            "dates": {"a": DAY, "b": DAY},
            "items": list(items),
        }
    )


def schedule(index, items, **kwargs):
    return plan_shopping(index, Shopping.model_validate({"items": items, **kwargs}))


def chosen(data):
    return data["plans"][data["recommended"]]


def flyer(**overrides):
    return row(
        "a-avis-51",
        500,
        **{
            "name": "Gulerødder · Danske 1 kg",
            "kind": "carrot",
            "source": "etilbudsavis",
            "qty": 1000,
            "starts": NEXT,
            "ends": END,
            "groupOffer": True,
            "flyer": True,
            "sale": True,
            **overrides,
        },
    )


@pytest.mark.parametrize("query", ["carrots", "gulerødder"])
def test_dated_single_product_ad_can_beat_a_shelf_price_without_claiming_a_barcode(
    query,
):
    shelf = row(
        "a-root",
        1200,
        name="Gulerødder",
        kind="carrot",
        qty=1000,
        codes=[CODE],
        ends=END,
    )
    index = market(shelf, flyer())
    need = [{"query": query, "amount": 1, "unit": "kg"}]
    data = schedule(index, need)
    trip = chosen(data)["trips"][0]
    assert data["complete"] and data["saving_vs_today"] == 700
    assert (trip["day"], trip["total"]) == (NEXT, 500)
    line = trip["lines"][0]
    assert line["confidence"] == "flyer" and line["starts"] == NEXT
    assert line["source"] == "etilbudsavis" and line["ends"] == END
    assert chosen(schedule(index, need, deadline=DAY))["total"] == 1200
    assert chosen(schedule(index, [{"item_id": "a-root"}]))["total"] == 1200
    assert chosen(schedule(index, [{"query": CODE}]))["total"] == 1200
    assert chosen(schedule(index, [{"item_id": "a-avis-51"}]))["total"] == 500


@pytest.mark.parametrize(
    "change",
    [
        {"variants": True},
        {"name": "Gulerødder eller løg · 1 kg"},
        {"name": "Gulerødder · Vælg mellem 3 slags"},
        {"name": "Gulerødder/æbler · 1 kg"},
        {"qty": None},
        {"sizeConflict": True},
        {"variableWeight": True},
        {"machineRead": True},
        {"fromPrice": True},
        {"starts": None},
        {"ends": None},
        {"source": "unverified"},
        {"flyer": False},
    ],
)
def test_ambiguous_promotions_stay_out_of_dated_plans(change):
    assert not schedule(market(flyer(**change)), [{"item_id": "a-avis-51"}])["plans"]


def test_single_ad_respects_membership_and_pack_limits():
    index = market(flyer(member=True, memberProgram="Test Plus", limit=1))
    line = {"query": "carrots", "unit": "kg", "amount": 1}
    assert not schedule(index, [line])["plans"]
    assert not schedule(index, [{**line, "amount": 1.1}], member=True)["plans"]
    selected = chosen(schedule(index, [line], member=True))["trips"][0]["lines"][0]
    assert selected["limit"] == 1 and selected["memberProgram"] == "Test Plus"


def test_shopping_plan_uses_other_onion_varieties_only_when_requested():
    index = market(
        row("a-onions", 1200, kind="onion", name="Danske løg"),
        row("b-spring", 799, kind="onion", name="Forårsløg i bundt"),
    )
    ordinary = schedule(index, [{"query": "onions"}])
    flexible = schedule(index, [{"query": "onions", "alternatives": ["spring onions"]}])
    assert chosen(ordinary)["total"] == 1200
    assert chosen(flexible)["total"] == 799


def test_two_shopping_dates_reprice_every_trip_and_exclude_checked_costs():
    cheese = row("a-cheese", 2000, ends=DAY)
    fruit = row(
        "a-fruit",
        1800,
        deposit=150,
        future=[{"day": NEXT, "price": 1000, "terms": {"sale": True, "ends": END}}],
    )
    index = market(cheese, fruit)
    items = [{"item_id": "a-cheese"}, {"item_id": "a-fruit", "amount": 2}]

    def run(**kwargs):
        return schedule(index, items, max_stores=1, store_fees={"a": 250}, **kwargs)

    result = run()
    best = chosen(result)
    assert result["complete"] and best["total"] == 4500
    assert result["saving_vs_today"] == 1350
    assert best["known_deposit"] == 300 and best["fee_total"] == 500
    assert [t["day"] for t in best["trips"]] == [DAY, NEXT]
    assert [t["lines"][0]["decision"] for t in best["trips"]] == ["buy_now", "wait"]
    assert best["trips"][1]["basket_path"] == "/#basket=1~a-fruit,2"
    assert chosen(run(minimum_trip_saving=1400))["total"] == 5850
    assert chosen(run(max_trips=1))["total"] == 5850
    assert chosen(run(deadline=DAY))["total"] == 5850
    assert chosen(run(minimum_trip_saving=2000, budget=4600))["total"] == 4500
    assert run(budget=4000)["over_budget_by"] == 500


def test_purchase_windows_ambiguous_prices_and_missing_coverage():
    index = market(
        row("a-today", 500),
        row("a-expired", 600, ends=DAY),
        row("a-meat", 750, starts=NEXT, ends=END),
        row("b-meat", 100, starts=NEXT, ends=END, groupOffer=True),
    )
    data = schedule(
        index,
        [
            {"item_id": "a-today", "earliest": NEXT},
            {"item_id": "a-expired"},
            {"query": "meat"},
        ],
        budget=5000,
    )
    assert not data["complete"] and data["missing"][0]["id"] == "1"
    assert data["saving_vs_today"] is None and data["within_budget"] is None
    assert chosen(data)["total"] == 1350 and data["today"] is None
    assert not schedule(index, [{"query": "meat", "latest": DAY}])["complete"]
    assert not schedule(
        index, [{"item_id": "a-expired"}, {"query": "meat"}], max_trips=1
    )["plans"]
    with pytest.raises(ValueError):
        schedule(index, [{"query": "meat"}], deadline="2027-01-11")
    with pytest.raises(ValidationError):
        schedule(
            index, [{"query": "meat", "id": "dup"}, {"query": "other", "id": "dup"}]
        )


def test_alternatives_membership_limits_and_surplus():
    index = market(
        row("a-wings", 1000, bundle={"count": 2, "price": 1500}),
        row("a-filet", 500, frozen=True),
        row("b-filet", 200, limit=1),
        row("b-wings", 400, member=True),
    )
    items = [
        {
            "query": "filet",
            "allow_frozen": False,
            "alternatives": ["wings"],
            "amount": 0.8,
            "unit": "kg",
        }
    ]
    line = chosen(schedule(index, items))["trips"][0]["lines"][0]
    assert line["matched_query"] == "wings" and line["total"] == 1500
    assert line["leftover"] == {"amount": 200, "unit": "g"}
    assert chosen(schedule(index, items, member=True))["total"] == 800
    assert chosen(schedule(index, items, member=True, stores=["a"]))["total"] == 1500
    assert not schedule(
        index, [{"query": "filet", "amount": 3, "allow_frozen": False}]
    )["complete"]


def test_exact_pack_vs_unverified_bottle_and_duplicate_purchase_limit():
    index = market(
        row("a-wine", 2000, codes=[CODE], qty=750, unit="ml"),
        row("b-wine", 1200, codes=[CODE], qty=375, unit="ml"),
        row("b-soda", 900, codes=[CODE], qty=750, unit="ml", starts=NEXT, ends=END),
    )
    assert chosen(schedule(index, [{"item_id": "a-wine"}]))["total"] == 900
    result = schedule(index, [{"query": "wine", "unit": "bottle"}])
    assert not result["plans"] and result["missing"][0]["review_only"]
    duplicate = schedule(
        index, [{"query": "wine"}, {"item_id": "a-wine"}], stores=["a"]
    )
    assert not duplicate["plans"] and duplicate["search_limited"]


def test_deals_and_actual_days_are_distinct():
    d = (date.fromisoformat(DAY) - date(1970, 1, 1)).days
    item = row(
        "a-juice",
        500,
        h=[["20261228", 500]] + [[f"202612{n}", 1000] for n in range(21, 27)],
        dailyRuns=[[d - 7, d - 5, 500], [d - 2, d, 1000]],
        kind="juice",
    )
    index = market(
        item, {**item, "id": "b-juice", "store": "b", "price": 200, "member": True}
    )
    data = insights.deals(index, Scope(), "", "juice", 90, 40, 5, 0)
    assert data["total"] == 1
    rated = data["items"][0]
    assert rated["prior_changes"]["count"] == 6 and rated["below_median_percent"] == 50
    assert rated["observed_frequency"] == {
        "days_observed": 5,
        "at_or_below": 3,
        "window_days": 90,
    }
    assert (
        insights.evaluate(index, item, 5, 1500)["confidence"] == "insufficient_history"
    )
    assert insights.browse(index, Scope(), "", 5, 0)["items"] == [
        {"category": "juice", "count": 1}
    ]


def test_label_cache_matches_gtin_and_preserves_unknowns(tmp_path):
    item = row("a-juice", 1000, codes=[CODE])
    index = market(item)
    assert labels.label(tmp_path, index, item)["status"] == "unknown"
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(
            200, json={"product": {"code": CODE, "nutriments": {"proteins_100g": 0.5}}}
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        for _ in range(2):
            fetch(client, CODE, tmp_path / "food-labels")
    assert len(calls) == 1
    result = labels.label(tmp_path, index, item)
    assert result["nutrition"] == {"proteins_100g": 0.5} and result["allergens"] is None
    (tmp_path / "rema-live.json").write_text(
        json.dumps(
            [{"id": 123, "barcodes": [CODE], "declaration": "<b>MÆLK</b> og vand"}]
        )
    )
    result = labels.label(
        tmp_path,
        index,
        {**item, "id": "rema1000-123", "store": "rema1000", "sourceDay": DAY},
    )
    assert result["declaration"] == "MÆLK og vand" and result["emphasised_terms"] == [
        "MÆLK"
    ]


def test_labels_require_one_compatible_visible_pack_and_matching_declaration(tmp_path):
    source = row("rema1000-123", 1095, store="rema1000", codes=[CODE], sourceDay=DAY)
    target = row("b-juice", 1020, codes=[CODE], sourceDay=DAY)
    (tmp_path / "rema-live.json").write_text(
        json.dumps(
            [{"id": 123, "barcodes": [CODE], "declaration": "Vand &amp; <b>mælk</b>"}]
        )
    )
    index = market(source, target)
    result = labels.label(tmp_path, index, target)
    assert result["declaration"] == "Vand & mælk"
    assert result["declaration_source"] == "REMA 1000"
    assert result["sources"][0]["item_id"] == source["id"]
    for different in (
        {"qty": 0},
        {"qty": 600},
        {"unit": "ml"},
        {"codes": [CODE, "5060337502290"]},
        {"possibleCodes": [CODE], "codes": []},
        {"localCodes": [CODE]},
        {"variantConflict": True},
        {"groupOffer": True},
    ):
        assert (
            labels.label(tmp_path, index, {**target, **different})["status"]
            == "unknown"
        )
    assert labels.label(tmp_path, market(target), target)["status"] == "unknown"


def test_nutrient_basis_is_reported_by_source_not_inferred_from_pack(tmp_path):
    item = row("a-juice", 1000, codes=[CODE], unit="ml")
    cache = tmp_path / "food-labels"
    cache.mkdir()
    path = cache / (CODE.zfill(14) + ".json")
    product = {
        "code": CODE,
        "nutrition_data_per": "100g",
        "ingredients_text_da": "Mælk og <b>vand</b>",
        "allergens_tags": ["en:milk"],
        "traces_tags": [],
        "nutriments": {
            "energy-kcal_100g": 45,
            "saturated-fat_100g": 0,
            "salt_100g": 0.1,
            "salt_modifier": "<",
            "proteins_100g": -1,
            "fiber_100g": True,
        },
    }
    path.write_text(json.dumps({"product": product}))
    result = labels.label(tmp_path, market(item), item)
    assert result["nutrition_basis"] == "100g"
    assert result["nutrition"] == {
        "energy-kcal_100g": 45,
        "saturated-fat_100g": 0,
        "salt_100g": 0.1,
    }
    assert result["nutrition_modifiers"] == {"salt_100g": "<"}
    assert result["declaration_source"] == "Open Food Facts"
    assert result["allergens"] == ["en:milk"] and result["traces"] is None
    assert result["declaration"] == "Mælk og vand"
    path.write_text(json.dumps({"product": {**product, "code": "5060337502290"}}))
    assert labels.label(tmp_path, market(item), item)["status"] == "unknown"


def test_label_cache_preserves_cooldown_after_refusal(tmp_path):
    calls = []

    def handler(request):
        calls.append(request)
        assert "nutrition_data_per" in request.url.params["fields"]
        return httpx.Response(429, headers={"Retry-After": "120"})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        for code in (CODE, "5060337502290"):
            assert fetch(client, code, tmp_path) == "paused"
    assert len(calls) == 1


@pytest.mark.parametrize(
    ("store", "expected"),
    [
        ("nemlig", "https://www.nemlig.com/kurv?topup=1&skus=123-2,456-3"),
        ("bilkatogo", "https://www.bilkatogo.dk/s?pl=id%20123,456"),
    ],
)
def test_current_online_quotes_and_trips_only_offer_review_links(store, expected):
    from planner import Basket, quote_basket

    items = [row(f"{store}-{sku}", 500, store=store, online=True) for sku in (123, 456)]
    index = Market(
        {"day": DAY, "stores": {store: store}, "dates": {store: DAY}, "items": items}
    )
    need = [
        {"id": "line" + str(i), "item_id": item["id"], "amount": i + 2}
        for i, item in enumerate(items)
    ]
    quote = quote_basket(index, Basket.model_validate({"lines": need}))
    assert quote["best"]["store_link"] == expected
    trip = chosen(schedule(index, need, deadline=DAY))["trips"][0]
    assert trip["store_link"] == expected


def test_retailer_review_links_omit_uncertain_stale_and_mixed_carts():
    from references import store_link

    item = row("nemlig-55", 600, store="nemlig")
    for bad in (
        {"variants": True},
        {"store": "bilkatogo"},
        {"limit": 1},
        {"stale": True},
        {"id": "nemlig-55&redirect=other"},
    ):
        assert store_link([({**item, **bad}, 2)]) is None
    assert store_link([(item, 1), (item, 2)]) is None
    assert (
        store_link([(item, 1), (row("bilkatogo-4", 300, store="bilkatogo"), 1)]) is None
    )
