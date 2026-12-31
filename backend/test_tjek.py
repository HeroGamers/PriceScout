"""Synthetic weekly publications and anonymous eTilbudsavis responses."""

import base64
import json
import os
import time
from urllib.parse import unquote

import httpx
import pytest

import extra
from market import Market, Scope
from pricing import cost, money_rate
from products import enrich
from sources import etilbudsavis, leaflets, print_flyers, salling_flyers, tjek, weekly

DAY = "2026-12-31"
BUSINESS = {
    "publicId": "shop",
    "name": "REMA 1000",
    "countryCode": "DK",
    "slugs": ["REMA-1000"],
    "primaryCategoryId": "groceries",
}
PUBLICATION = {
    "id": "weekly",
    "label": "Uge 1",
    "validFrom": "2027-01-01T23:00:00.000Z",
    "validUntil": "2027-01-09T23:00:00.000Z",
    "publish": "2026-12-30T10:00:00.000Z",
    "thumb": "https://example.org/omit-me",
}
BOOK = {
    "store": "rema1000",
    "business": "shop",
    "slug": "REMA-1000",
    "edition": "weekly",
    "starts": "2027-01-02",
    "ends": "2027-01-09",
}
AD = {
    "publicId": "root-veg",
    "business": BUSINESS,
    "businessPublicId": "shop",
    "publicationPublicId": "weekly",
    "name": "Danske gulerødder",
    "description": "1 kg",
    "currencyCode": "DKK",
    "departmentSlug": "fruits-and-vegetables",
    "unitPrice": 5,
    "price": 5,
    "baseUnit": "kilogram",
    "unitSymbol": "kg",
    "unitSizeFrom": 1,
    "unitSizeTo": 1,
    "pieceCountFrom": 1,
    "pieceCountTo": 1,
    "validFrom": "2027-01-01T23:00:00+0000",
    "validUntil": "2027-01-09T22:59:59+0000",
    "visibleFrom": "2026-12-30T10:00:00+0000",
    "image": "https://example.org/omit-me",
}


def fronts(*books, business=BUSINESS):
    return [
        [
            "groceries",
            [{"category": "groceries", "business": business, "publications": books}],
        ]
    ]


def test_grocery_editions_and_midnight():
    other = dict(PUBLICATION, id="other", label="Nonfood uge 1")
    data = fronts(PUBLICATION, other, PUBLICATION)
    assert tjek.editions(data, DAY) == [BOOK]
    letkob = dict(BUSINESS, name="LET-KØB", slugs=["LET-KOB"])
    (branch,) = tjek.editions(fronts(PUBLICATION, business=letkob), DAY)
    assert branch == dict(BOOK, store="letkob", slug="LET-KOB")
    for fields in ({"countryCode": "SE"}, {"isWebstore": True}, {"name": "Other"}):
        assert not tjek.editions(fronts(PUBLICATION, business=BUSINESS | fields), DAY)
    assert not tjek.editions(data, "2027-01-10")
    summer = dict(
        PUBLICATION,
        validFrom="2027-06-01T22:00:00Z",
        validUntil="2027-06-08T22:00:00Z",
    )
    (book,) = tjek.editions(fronts(summer), "2027-06-01")
    assert (book["starts"], book["ends"]) == ("2027-06-02", "2027-06-08")


def test_product_window_can_be_shorter_than_edition():
    (row,) = tjek.parse(dict(AD, validFrom="2027-01-06T23:00:00Z"), BOOK, DAY)
    assert row["sourceDay"] == DAY
    assert row["starts"] == "2027-01-07" and row["ends"] == "2027-01-09"
    assert (row["price"], row["qty"], row["unit"]) == (500, 1000, "g")
    assert row["link"] == "https://etilbudsavis.dk/REMA-1000?offer=root-veg"
    assert row["codes"] == [] and "image" not in row


def test_weekend_offer_survives_cover_end(tmp_path):
    cover = dict(BOOK, starts="2026-12-27", ends=DAY)
    ad = dict(AD, validUntil="2027-01-03T22:59:59Z")
    (row,) = tjek.parse(ad, cover, DAY)
    (tmp_path / "offers-weekend.json").write_text(
        json.dumps(dict(cover, day=DAY, offers=[row]))
    )
    assert tjek.cached("2027-01-03", tmp_path) == {("rema1000", "weekly"): [row]}
    assert not tjek.cached("2027-01-04", tmp_path)


@pytest.mark.parametrize(
    "fields",
    [
        {"price": None, "fromPrice": 5},
        {"price": None, "relativeSavings": 25, "unitPrice": 0},
        {"price": 0},
        {"price": True},
        {"name": ["bad"]},
        {"description": {"text": "1 kg"}},
        {"currencyCode": "EUR"},
        {"departmentSlug": "entertainment"},
        {"pieceCountMin": 2},
        {"pieceCountGet": 3, "pieceCountGetFor": 2},
        {"description": "1 kg. Ved køb af 2 stk."},
        {"description": "1 kg. Kuponpris ved køb på min. 200 kr."},
        {"description": "1 kg. Inkl. pant"},
        {"description": "1 kg. Maks. 3 stk.", "pieceCountMax": 6},
        {"description": "500 g."},
        {"appPrice": 4, "membershipPrice": 3},
        {"validUntil": "2026-12-30T22:59:59Z"},
        {"visibleFrom": "2027-01-03T08:00:00Z"},
    ],
)
def test_unsupported_offers(fields):
    assert not tjek.parse(AD | fields, BOOK, DAY)


@pytest.mark.parametrize(
    "label",
    [
        "80-250 g. Flere varianter. Pr. kg max. v/merkøb 112.50",
        "Vælg 5 ingredienser. 50-550 g.",
        "380-500 g. Kan kombineres med merkøbet på frokostmarkedet.",
        "1 kg. Pr. kg v/ merkøb 5,00. 4 poser. Pr. pose 5,-",
    ],
)
def test_unconfirmed_bundle_price_is_not_a_single_item(label):
    assert not tjek.parse(dict(AD, description=label), BOOK, DAY)


def test_multi_buy_with_confirmed_total_and_pack_count():
    ad = dict(
        AD,
        description="A 230 ml. Flere varianter. Pr. liter v/ merkøb 76,09 2 stk.",
        unitSymbol="ml",
        baseUnit="liter",
        unitSizeFrom=230,
        unitSizeTo=230,
        pieceCountFrom=2,
        pieceCountTo=2,
        price=35,
        unitPrice=76.09,
    )
    (row,) = tjek.parse(ad, BOOK, DAY)
    assert (row["price"], row["qty"], row["packCount"]) == (3500, 460, 2)
    assert not tjek.parse(dict(ad, unitSizeTo=250), BOOK, DAY)
    assert not tjek.parse(
        dict(ad, description="Vælg 3 saucer. 230 ml. 2 stk."), BOOK, DAY
    )


def test_fixed_multipack_range_and_limits():
    ad = dict(
        AD,
        name="Danskvand",
        description="6 x 33 cl. Ekskl. pant. Maks. 3 pakker pr. kunde.",
        unitSymbol="cl",
        baseUnit="liter",
        unitSizeFrom=33,
        unitSizeTo=33,
        pieceCountFrom=6,
        pieceCountTo=6,
        pieceCountMax=3,
        price=19.95,
        unitPrice=10.08,
    )
    (row,) = tjek.parse(ad, BOOK, DAY)
    assert (row["qty"], row["unit"], row["packCount"]) == (1980, "ml", 6)
    assert row["price"] == 1995 and row["limit"] == 3 and not row.get("deposit")
    assert cost(row, 4) is None
    (group,) = tjek.parse(dict(ad, unitSizeTo=50), BOOK, DAY)
    assert group["variants"] and not group["qty"] and not group.get("packCount")
    assert not tjek.parse(dict(ad, unitPrice=40), BOOK, DAY)


@pytest.mark.parametrize(
    "label", ["1 liter/1 kg", "1 kg eller 500 g", "1 kg./2 x 250 g"]
)
def test_multiple_label_sizes_override_a_single_structured_size(label):
    (row,) = tjek.parse(dict(AD, description=label), BOOK, DAY)
    assert row["variants"] and not row["qty"] and not row.get("packCount")


def test_piece_count_and_over_price():
    eggs = dict(
        AD,
        name="Skrabeæg",
        description="M/L",
        baseUnit="piece",
        unitSymbol="pcs",
        unitSizeFrom=10,
        unitSizeTo=10,
        price=20,
        unitPrice=2,
        pieceCountMax=2,
    )
    (row,) = tjek.parse(eggs, BOOK, DAY)
    enrich([row])
    assert not row["qty"] and row["packCount"] == 10 and row["limit"] == 2
    assert money_rate(row) == 200
    desc = "1 kg. Ved køb af flere end 6 stk. pr. dag er prisen 9.95 pr. stk."
    (sale,) = tjek.parse(dict(AD, description=desc), BOOK, DAY)
    assert sale["limit"] == 6 and cost(sale, 7) == 3995
    (sale,) = tjek.parse(
        dict(AD, description=desc.replace("9.95", "op til 9.95")), BOOK, DAY
    )
    assert cost(sale, 7) is None


def test_case_with_individual_can_limit():
    ad = dict(
        AD,
        name="Danskvand",
        description="33 cl. Ex. pant 24 stk. 7.58 pr. liter Ved køb af flere end 72 stk. pr. dag er prisen op til 5.95 pr. stk.",
        unitSymbol="cl",
        baseUnit="liter",
        unitSizeFrom=33,
        unitSizeTo=33,
        pieceCountFrom=24,
        pieceCountTo=24,
        pieceCountMax=72,
        price=60,
        unitPrice=7.58,
    )
    (case,) = tjek.parse(ad, BOOK, DAY)
    assert case["limit"] == 3 and case["packCount"] == 24 and case["qty"] == 7920
    assert cost(case, 3) == 18000 and cost(case, 4) is None

    book = dict(BOOK, store="bilka", day=DAY, url="https://example.org/weekly")
    proof = {
        "label": ad["name"],
        "page": 2,
        "ml": 330,
        "count": 24,
        "price": 6000,
        "container": "can",
    }
    future = tjek.parse(ad, book, DAY)
    salling_flyers.attach_ad([], future, book, proof, DAY)
    (printed,) = future
    assert printed["source"] == "salling-flyer"
    assert printed["pieces"] == printed["packCount"] == 24
    assert printed["limit"] == 3 and printed["deposit"] == 2400

    # Equal volumes can refer to different packs.
    future = tjek.parse(ad, book, DAY)
    salling_flyers.attach_ad([], future, book, dict(proof, count=12, ml=660), DAY)
    assert len(future) == 2


@pytest.mark.parametrize("kind", ["membershipPrice", "appPrice"])
def test_public_and_conditional_prices_have_independent_ids(kind):
    ad = dict(
        AD,
        name="Mørbrad",
        description="Pr. ½ kg. Maks. 2 stk. pr. kunde.",
        unitSizeFrom=0.5,
        unitSizeTo=0.5,
        price=89.95,
        unitPrice=179.9,
        pieceCountMax=2,
    )
    public, member = tjek.parse(ad | {kind: 69.95}, BOOK, DAY)
    assert public["price"] == 8995 and not public.get("member")
    assert public["memberOffer"]["id"] == member["id"]
    assert member["publicOffer"]["id"] == public["id"]
    assert member["price"] == 6995 and member["member"] and member["limit"] == 2
    assert public["variableWeight"] and member["variableWeight"]
    assert Scope().includes(public) and not Scope().includes(member)
    assert Scope(member=True).includes(member)


@pytest.mark.parametrize(
    ("desc", "symbol", "size", "variable"),
    [
        ("Pris pr. 1/2 kg", "kg", 0.5, True),
        ("Pr. kg 10,00", "kg", 0.5, True),
        ("500 g. Pr. kg 10,00", "g", 500, False),
        ("10.00 pr. kg", "g", 500, False),
    ],
)
def test_price_basis_and_fixed_packs(desc, symbol, size, variable):
    ad = dict(
        AD,
        description=desc,
        unitSymbol=symbol,
        unitSizeFrom=size,
        unitSizeTo=size,
        unitPrice=10,
    )
    (row,) = tjek.parse(ad, BOOK, DAY)
    assert row["qty"] == 500 and bool(row.get("variableWeight")) is variable


def test_app_only_price_is_never_public():
    ad = dict(AD, price=None, appPrice=5)
    (row,) = tjek.parse(ad, BOOK | {"store": "lidl"}, DAY)
    assert row["member"] and row["memberProgram"] == "Lidl Plus"
    assert "publicOffer" not in row
    (coupon,) = tjek.parse(dict(AD, description="Kun med Lidl Plus"), BOOK, DAY)
    assert coupon["member"]
    (coupon,) = tjek.parse(dict(AD, description="Netto+ tilbud"), BOOK, DAY)
    assert coupon["member"]


def test_print_proof_keeps_both_linked_prices():
    book = dict(BOOK, store="fotex", day=DAY, url="https://example.org/weekly")
    public, member = tjek.parse(dict(AD, appPrice=4), book, DAY)
    assert member["id"] == public["id"] + "-plus"
    proof = {
        "label": AD["name"],
        "page": 2,
        "qty": 1000,
        "count": 1,
        "unit": "g",
        "price": 500,
        "plus": 400,
    }
    future = [public, member]
    salling_flyers.attach_ad([], future, book, proof, DAY)
    assert len(future) == 2
    by_id = {r["id"]: r for r in future}
    regular = by_id[member["publicOffer"]["id"]]
    assert regular["source"] == "salling-flyer"
    assert by_id[regular["memberOffer"]["id"]] == member
    (coop,) = tjek.parse(AD, dict(BOOK, store="365discount"), DAY)
    assert coop["id"] == "365discount-eta-root-veg"


def test_confirmed_pack_and_deposit_apply_to_the_linked_member_price():
    book = dict(BOOK, store="fotex", day=DAY, url="https://example.org/weekly")
    ad = dict(
        AD,
        name="Danskvand",
        description="50 cl. Flere varianter.",
        unitSymbol="cl",
        baseUnit="liter",
        unitSizeFrom=50,
        unitSizeTo=50,
        unitPrice=10,
        appPrice=4,
    )
    proof = {
        "label": ad["name"],
        "page": 2,
        "ml": 500,
        "count": 1,
        "price": 500,
        "container": "can",
        "plus": 400,
        "plusRate": 800,
        "limit": 3,
    }
    future = tjek.parse(ad, book, DAY)
    salling_flyers.attach_ad([], future, book, proof, DAY)
    member, public = future
    assert (public["price"], member["price"]) == (500, 400)
    assert member["deposit"] == public["deposit"] == 100
    assert member["pieces"] == 1 and member["pieceSize"] == 500
    assert member["container"] == "can" and member["depositSource"] == "pant-a"
    assert member["printedRate"] == 800 and member["flyerPage"] == 2
    assert member["limit"] == 3 and cost(member, 4) is None

    # A different app price is a different advertisement.
    future = tjek.parse(dict(ad, appPrice=3), book, DAY)
    other_member = future[1]
    salling_flyers.attach_ad([], future, book, proof, DAY)
    assert "deposit" not in other_member and "flyerPage" not in other_member


def test_print_proof_preserves_exact_local_dates_and_purchase_conditions():
    book = dict(BOOK, store="fotex", day=DAY, url="https://example.org/weekly")
    ad = dict(
        AD,
        description="Partivare. 1 kg. Ved køb af flere end 6 stk. er prisen 9.95 pr. stk.",
    )
    proof = {
        "label": AD["name"],
        "page": 2,
        "qty": 1000,
        "count": 1,
        "unit": "g",
        "price": 500,
    }
    future = tjek.parse(ad, book, DAY)
    salling_flyers.attach_ad([], future, book, proof, DAY)
    (printed,) = future
    assert printed["limited"] and printed["limit"] == 6 and cost(printed, 7) == 3995
    future = tjek.parse(ad, book, DAY)
    salling_flyers.attach_ad([], future, dict(book, starts="2027-01-03"), proof, DAY)
    assert [r["starts"] for r in future] == ["2027-01-02", "2027-01-03"]


def test_standalone_retailer_print_link_survives_direct_confirmation(tmp_path):
    proof = {
        "title": AD["name"],
        "page": 2,
        "qty": 1000,
        "unit": "g",
        "price": 500,
        "limit": 1,
    }
    book = dict(BOOK, store="kvickly", day=DAY, offers=[proof])
    (tmp_path / "kvickly.json").write_text(json.dumps(book))
    original = []
    print_flyers.attach([], original, {}, {}, DAY, tmp_path)
    assert original[0]["id"].startswith("kvickly-print-")
    future = tjek.parse(AD, book, DAY)
    print_flyers.attach([], future, {}, {}, DAY, tmp_path)
    (confirmed,) = future
    assert confirmed["id"] == original[0]["id"]
    assert confirmed["source"] == "print-flyer" and confirmed["limit"] == 1
    assert confirmed["alsoFrom"] == "etilbudsavis" and confirmed["link"]

    # The price pair keeps its original reciprocal IDs.
    future = tjek.parse(dict(AD, appPrice=4), book, DAY)
    print_flyers.attach([], future, {}, {}, DAY, tmp_path)
    assert future[0]["id"] == future[1]["publicOffer"]["id"]
    assert future[1]["limit"] == future[0]["limit"] == 1
    future = tjek.parse(AD, book, DAY)
    (tmp_path / "kvickly.json").write_text(json.dumps(dict(book, starts="2027-01-03")))
    print_flyers.attach([], future, {}, {}, DAY, tmp_path)
    assert future[0]["starts"] == "2027-01-02" and "printEvidence" not in future[0]


def decode(request):
    assert request.method == "POST" and request.url == tjek.URL
    assert set(request.headers) == {
        "host",
        "content-type",
        "content-length",
        "user-agent",
        "accept",
        "x-location",
    }
    assert "PriceScout" in request.headers["user-agent"]
    assert json.loads(unquote(request.headers["x-location"])) == {
        "country": "DK",
        "city": "København",
        "latitude": 55.68,
        "longitude": 12.57,
        "geohash": "u3buy01",
        "mode": "fallback",
    }
    body = json.loads(request.content)
    assert list(body) == ["data"]
    (key,) = body["data"]
    operation, params = json.loads(base64.b64decode(key, validate=True))
    return key, operation, params


def success(key, value):
    return httpx.Response(
        200,
        json={"key": key, "status": "success", "value": value},
        headers={"Set-Cookie": "ignored=unused"},
    )


@pytest.fixture(autouse=True)
def no_delay(monkeypatch):
    monkeypatch.setattr(tjek.time, "sleep", lambda seconds: None)


def test_anonymous_paging_cache_and_rollover(tmp_path):
    calls = []

    def handle(request):
        key, operation, params = decode(request)
        calls.append(operation)
        if operation == "groupedFronts":
            assert params is None
            return success(key, fronts(PUBLICATION))
        page = params["pagination"]
        assert params == {
            "pagination": {"limit": 100, "offset": 100 * (len(calls) - 2)},
            "sort": ["popularity_desc"],
            "sources": ["publication"],
            "publicationIds": ["weekly"],
        }
        ads = [dict(AD, publicId=f"item-{n}", name=f"Grønt {n}") for n in range(100)]
        if page["offset"]:
            ads = [dict(AD, appPrice=4, validFrom="2027-01-06T23:00:00Z")]
        return success(key, {"data": ads, "metadata": {"pagination": page}})

    cache = tmp_path / "direct"
    with httpx.Client(
        transport=httpx.MockTransport(handle),
        headers={"X-Test": "unused", "X-Location": "unused"},
        cookies={"test": "unused"},
        auth=("sample", "unused"),
    ) as client:
        assert not tjek.collect(client, {"rema1000"}, DAY, cache)
        assert tjek.collect(client, {"rema1000"}, BOOK["starts"], cache) == {"rema1000"}
    assert calls == ["groupedFronts", "offers", "offers"]
    for path in cache.glob("*.json"):
        assert "omit-me" not in path.read_text() and "unused" not in path.read_text()
    assert not tjek.cached("2026-12-30", cache)
    assert not tjek.cached("2027-01-10", cache)
    books = tjek.cached(DAY, cache)
    assert len(books["rema1000", "weekly"]) == 102
    legacy = dict(books["rema1000", "weekly"][0], id="legacy", price=1234)
    (tmp_path / "offers-old.json").write_text(json.dumps([legacy]))
    items, upcoming, chains, dates = [], [], {}, {}
    tjek.attach(items, upcoming, chains, dates, DAY, books)
    etilbudsavis.attach(
        items, upcoming, chains, dates, DAY, tmp_path, skip_editions=books
    )
    assert not items and len(upcoming) == 102 and dates["rema1000"] == DAY
    assert upcoming[0]["id"] == "rema1000-avis-item-0"
    enrich(upcoming)
    snapshot = {
        "day": DAY,
        "items": items,
        "upcoming": upcoming,
        "stores": chains,
        "dates": dates,
    }
    jan2 = Market(snapshot, "2027-01-02")
    assert len(jan2.current) == 100 and len(jan2.upcoming) == 2
    jan7 = Market(snapshot, "2027-01-07")
    assert len(jan7.current) == 102 and not jan7.upcoming
    assert not Market(snapshot, "2027-01-10").rows


def test_foreign_market_does_not_replace_danish_index(tmp_path):
    def handle(request):
        key, operation, _ = decode(request)
        assert operation == "groupedFronts"
        shop = dict(BUSINESS, name="Netto", countryCode="DE")
        return success(key, fronts(PUBLICATION, business=shop))

    index = tmp_path / "index.json"
    index.write_text(json.dumps([BOOK]))
    os.utime(index, (0, 0))
    with (
        httpx.Client(transport=httpx.MockTransport(handle)) as client,
        pytest.raises(ValueError, match="weekly index for Denmark"),
    ):
        tjek.collect(client, {"netto"}, DAY, tmp_path)
    assert json.loads(index.read_bytes()) == [BOOK]


@pytest.mark.parametrize(
    "failure",
    [
        "wrong-echo",
        "wrong-store",
        "wrong-edition",
        "duplicate",
        "bad-offset",
        "failed",
        "busy",
    ],
)
def test_incomplete_edition_leaves_prior_cache(tmp_path, failure):
    calls = []

    def handle(request):
        key, operation, params = decode(request)
        calls.append(operation)
        page = params["pagination"]
        if not page["offset"]:
            ads = [dict(AD, publicId=f"item-{i}") for i in range(100)]
        else:
            ads = [AD.copy()]
            if failure == "wrong-echo":
                key = "other"
            if failure == "wrong-store":
                ads[0]["businessPublicId"] = "other"
            if failure == "wrong-edition":
                ads[0]["publicationPublicId"] = "other"
            if failure == "duplicate":
                ads[0]["publicId"] = "item-0"
            if failure == "bad-offset":
                page["offset"] = 0
            if failure == "failed":
                return httpx.Response(200, json={"key": key, "status": "error"})
            if failure == "busy":
                return httpx.Response(429, headers={"Retry-After": "200000"})
        return success(key, {"data": ads, "metadata": {"pagination": page}})

    (tmp_path / "index.json").write_text(json.dumps([BOOK]))
    path = tmp_path / "offers-rema1000-weekly.json"
    prior = dict(BOOK, day=DAY, offers=tjek.parse(AD, BOOK, DAY))
    path.write_text(json.dumps(prior))
    os.utime(path, (0, 0))
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        now = time.time()
        with pytest.raises(ValueError):
            tjek.collect(client, {"rema1000"}, DAY, tmp_path)
        assert json.loads(path.read_bytes()) == prior
        if failure == "busy":
            assert float((tmp_path / "retry-after").read_text()) >= now + 200000
            with pytest.raises(ValueError, match="paused"):
                tjek.collect(client, {"rema1000"}, DAY, tmp_path)
        assert calls == ["offers", "offers"]


def test_fallback_is_per_edition():
    doc = {
        "chain": "Rema 1000",
        "fields": ["avisId", "tilbudId", "navn", "beskrivelse", "pris", "fra", "til"],
        "updated": DAY,
        "items": [
            [
                "weekly",
                "root-veg",
                "Danske gulerødder",
                "1 kg",
                5,
                "2027-01-01",
                "2027-01-09",
            ],
            ["special", "other", "Ost", "500 g", 25, DAY, DAY],
        ],
    }
    direct = {("rema1000", "weekly"): tjek.parse(AD, BOOK, DAY)}
    fallback = list(extra.flyers([doc], DAY, include_future=True))
    assert fallback[0]["id"] == direct["rema1000", "weekly"][0]["id"]
    assert list(
        extra.flyers([doc], DAY, include_future=True, skip_editions=direct)
    ) == [fallback[1]]


def test_secondary_downloads_only_for_uncovered_chains(tmp_path, monkeypatch):
    calls = []

    def handle(request):
        calls.append(request.url.path)
        if request.url.path.startswith("/partner/"):
            result = {
                "optionsForFilters": {"chains": [{"id": i, "count": 1} for i in [1, 2]]}
            }
            props = json.dumps({"props": {"pageProps": {"searchResult": result}}})
            return httpx.Response(
                200, text=f'<script id="__NEXT_DATA__">{props}</script>'
            )
        if request.url.path.endswith("offers-search/dk"):
            assert request.url.params["chain[]"] == "2"
            page = {"items": [{"chain": {"id": 2}}], "totalNumberOfItems": 1}
            return httpx.Response(200, json={"pageOfOrganicProductOffers": page})
        return httpx.Response(200, text="")

    covered = {"brugsen"}
    chains = {1: ("brugsen", "Brugsen"), 2: ("kvickly", "Kvickly")}
    monkeypatch.setattr(weekly, "CHAINS", chains)
    monkeypatch.setattr(
        leaflets, "CHAINS", {key: (key, name) for key, name in chains.values()}
    )
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        weekly.collect(client, tmp_path / "weekly", skip_stores=covered)
        leaflets.collect(client, tmp_path / "leaflets", skip_stores=covered)
        assert calls == [
            "/partner/superbrugsen-122",
            "/api/api/product-offers-search/dk",
            "/tilbudsavis/kvickly/",
        ]
        # The second chain is cached. There is no reason to reload the index.
        calls.clear()
        weekly.collect(client, tmp_path / "weekly", skip_stores=covered)
        leaflets.collect(
            client, tmp_path / "leaflets", skip_stores={"brugsen", "kvickly"}
        )
        assert not calls


def test_one_app_price_does_not_replace_an_existing_weekly_feed(tmp_path):
    day = BOOK["starts"]
    (tmp_path / "index.json").write_text(json.dumps([BOOK]))
    path = tmp_path / "offers-rema1000-weekly.json"
    old = [tjek.parse(dict(AD, publicId=f"item-{i}"), BOOK, DAY)[0] for i in range(10)]
    path.write_text(json.dumps(dict(BOOK, day=DAY, offers=old)))
    os.utime(path, (0, 0))

    def handle(request):
        key, _, params = decode(request)
        return success(
            key,
            {
                "data": [dict(AD, price=None, appPrice=5)],
                "metadata": {"pagination": params["pagination"]},
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        with pytest.raises(ValueError, match="incomplete"):
            tjek.collect(client, {"rema1000"}, day, tmp_path)
        assert tjek.cached(day, tmp_path)["rema1000", "weekly"] == old
        path.unlink()
        assert not tjek.collect(client, {"rema1000"}, day, tmp_path)
        (member,) = tjek.cached(day, tmp_path)["rema1000", "weekly"]
        assert member["member"]


def test_same_id_with_revised_date_and_price_replaces_stale_mirror():
    public, member = tjek.parse(dict(AD, appPrice=4), BOOK, DAY)
    old = dict(public, price=800, starts=DAY, source="hverdag")
    del old["memberOffer"]
    current, future = [old], []
    tjek.attach(
        current, future, {}, {}, DAY, {("rema1000", "weekly"): [public, member]}
    )
    assert current == [] and future == [public, member]


@pytest.mark.parametrize("revised", [True, False])
def test_same_offer_id_revised_in_another_edition_keeps_latest_price_pair(revised):
    other = dict(BOOK, edition="later")
    before = tjek.parse(AD if revised else dict(AD, appPrice=4), BOOK, "2026-12-30")
    after = tjek.parse(dict(AD, appPrice=4) if revised else AD, other, DAY)
    books = {("rema1000", "weekly"): before, ("rema1000", "later"): after}
    for order in [books, dict(reversed(books.items()))]:
        future = []
        tjek.attach([], future, {}, {}, DAY, order)
        assert future == after


def test_compatible_mirror_and_distinct_advertisements():
    (ad,) = tjek.parse(AD, BOOK, DAY)
    direct = {("rema1000", "weekly"): [ad]}
    old = dict(ad, id="print-version", source="hverdag", starts="2027-01-01")
    current, future = [old], []
    tjek.attach(current, future, {}, {}, "2027-01-01", direct)
    assert current == []
    assert future == [dict(ad, id="print-version")]
    for fields in (
        {"source": "tilbudsugen"},
        {"name": "Danske gulerødder · 1 kg, økologisk"},
        {"qty": 500},
        {"limit": 1},
        {"member": True},
        {"ends": "2027-01-08"},
    ):
        existing = old | fields
        future = [existing]
        tjek.attach([], future, {}, {}, DAY, direct)
        assert future == [existing, ad]


def test_parallel_editions_only_merge_equivalent_prices_and_conditions():
    book = dict(BOOK, store="brugsen")
    print_book = dict(book, edition="print")
    ad = dict(AD, description="Begrænset parti. 1 kg.", appPrice=4)
    same = dict(ad, publicId="other", description="1 kg. Begrænset parti. 1 pose")
    original = tjek.parse(ad, book, DAY)
    duplicate = tjek.parse(same, print_book, DAY)
    distinct = [
        {"publicId": "limit", "pieceCountMax": 1},
        {"publicId": "flavour", "description": "Økologisk. 1 kg. Begrænset parti."},
        {"publicId": "price", "appPrice": 3},
        {"publicId": "date", "validUntil": "2027-01-08T22:59:59Z"},
        {"publicId": "size", "unitSizeTo": 2},
    ]
    other = [r for f in distinct for r in tjek.parse(same | f, print_book, DAY)]
    assert len(other) == 2 * len(distinct)
    books = {("brugsen", "weekly"): original, ("brugsen", "print"): duplicate + other}
    future = []
    tjek.attach([], future, {}, {}, DAY, books)
    assert future == original + other
    by_id = {row["id"]: row for row in future}
    for row in future:
        if row.get("member"):
            regular = by_id[row["publicOffer"]["id"]]
            assert regular["memberOffer"]["id"] == row["id"]


def test_matching_text_is_insufficient_within_one_edition():
    first = tjek.parse(AD, BOOK, DAY)
    second = tjek.parse(dict(AD, publicId="other"), BOOK, DAY)
    future = []
    tjek.attach([], future, {}, {}, DAY, {("rema1000", "weekly"): first + second})
    assert future == first + second


@pytest.mark.parametrize("reverse", [False, True])
def test_parallel_editions_prefer_complete_price_and_size_evidence(reverse):
    book = dict(BOOK, store="brugsen")
    other = dict(book, edition="print")
    pair = tjek.parse(dict(AD, membershipPrice=4), book, DAY)
    duplicate = tjek.parse(
        dict(
            AD,
            publicId="member",
            price=None,
            membershipPrice=4,
            unitPrice=4,
            description="1 kg. Medlemspris",
        ),
        other,
        DAY,
    )
    assert len(duplicate) == 1 and duplicate[0]["member"]
    # One edition indexes the very same pack by piece. Its label still
    # declares the weight, so prefer the checked metric listing.
    pack = dict(AD, publicId="pack", name="Æbler", description="1 kg. 1 pose")
    metric = tjek.parse(pack, book, DAY)
    piece = tjek.parse(
        dict(
            pack,
            publicId="piece",
            baseUnit="piece",
            unitSymbol="pcs",
            description="1 kg.",
        ),
        other,
        DAY,
    )
    assert len(piece) == 1 and piece[0]["qty"] == 0
    rows = [
        (("brugsen", "weekly"), pair + metric),
        (("brugsen", "print"), duplicate + piece),
    ]
    future = []
    tjek.attach([], future, {}, {}, DAY, dict(reversed(rows) if reverse else rows))
    assert future == pair + metric


def test_print_spacing_does_not_create_an_extra_offer():
    book = dict(BOOK, store="brugsen")
    titles = ["500 g / 1 kg", "500 g/1 kg", "400 g/1 kg"]
    books = {}
    for n, label in enumerate(titles):
        edition = str(n)
        books["brugsen", edition] = tjek.parse(
            dict(AD, publicId=edition, description=label),
            dict(book, edition=edition),
            DAY,
        )
    future = []
    tjek.attach([], future, {}, {}, DAY, books)
    assert [r["edition"] for r in future] == ["0", "2"]


def test_store_selection():
    assert not tjek.selection("")
    assert tjek.selection("all") == set(tjek.CHAINS)
    assert tjek.selection("lidl, REMA1000,lidl") == {"lidl", "rema1000"}
    with pytest.raises(ValueError, match="Unknown"):
        tjek.selection("unknown")
