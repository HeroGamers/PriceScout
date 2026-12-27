"""A public promotion can cover more products than its sample image or GTIN."""

import json

import httpx
import pytest

from market import Market, Scope
from products import enrich
from sources import members, supplement
from sources.cache import save

DAY = "2026-12-27"
COOP = """
<div class="chain-wrapper">
<img class="chain-logo" src="/assets/images/chain/logo-kvickly.png?height=48"/>
<div class="personal-offer-wrapper">
<a data-offertype="2" data-fancy-personal-offer="1361474"></a>
<p class="valid-period">27. dec. - 31. dec.
<div class="price-wrapper"><p class="buy-price">79<sup>00</sup></p></div>
<p class="price-normal">Pris ikke-medlem 99,00</p>
<p class="price-comparison">Literpris 105,33</p>
<p class="offer-title">1 flaske 1000 Stories <span class="item-amount">- 75 cl.</span></p>
</div></div>"""
CARD = {
    "id": "A532607099-0100870603-11353376",
    "title": "KitKat plade ",
    "description": "99 g.",
    "currency": "DKK",
    "brand": "netto",
    "country": "dk",
    "membershipOffer": True,
    "personalizedOffer": False,
    "offerState": "active",
    "hidePrice": False,
    "price": 20,
    "promotedUOM": "EA",
    "type": "mixedbuy",
    "sales_EAN": "5741000123676",
    "unitPriceText": "Pr. kg 202,02",
    "startTime": "2026-12-27T01:00:00",
    "endTime": "2027-01-01T00:59:59",
}


def netto(data):
    state = json.dumps(
        {"carouselName": "nettoMembershipOffers", "offers": [data]},
        separators=(",", ":"),
    )
    return (
        '<li>Kun med Netto+ appen<a class="link-cover"><h5>KitKat plade</h5>'
        "<p>Ikke-medlemspris op til 25</p><p>20 <span>.</span> -</p><p>Udløb</p></a></li>"
        "<script>self.__next_f.push(" + json.dumps([1, state]) + ")</script>"
    )


def test_danish_date_ranges_need_a_plausible_current_year():
    assert members.current_window("27. dec. - 1. jan.", "2027-01-01") == (
        "2026-12-27",
        "2027-01-01",
    )
    assert members.current_window("1. dec. - 31. dec.", DAY) == (
        "2026-12-01",
        "2026-12-31",
    )
    for raw in (
        "27. dec. - 31. dec.",
        "27. nov. - 30. jan.",
        "31. feb. - 1. mar.",
        "20. dec. - 7. xxx.",
        "25-26",
    ):
        assert not members.current_window(raw, "2027-01-01")


def test_coop_member_amount_does_not_inherit_the_price_for_everyone(tmp_path):
    [item] = members.parse("coop-member", COOP, DAY)
    assert item["id"] == "kvickly-member-1361474"
    assert item["price"] == 7900 and item["member"] and item["qty"] == 750
    assert item["link"] == members.URLS["coop-member"]
    assert item["ends"] == "2026-12-31"
    for src, dst in (
        ("kvickly.png", "unknown.png"),
        ("105,33", "132,00"),
        ("1 flaske", "3 flasker"),
        ("79<sup>", "99<sup>"),
        ('data-offertype="2"', 'data-offertype="1"'),
    ):
        assert not members.parse("coop-member", COOP.replace(src, dst), DAY)
    save(tmp_path / "coop-member.json", [item])
    items, stores, dates = [], {}, {}
    members.attach(items, stores, dates, DAY, cache=tmp_path)
    enrich(items)
    market = Market({"items": items, "day": DAY, "stores": stores, "dates": dates}, DAY)
    assert not market.search("1000 Stories")
    assert market.search("1000 Stories", Scope(member=True))[0]["price"] == 7900
    assert not market.search("1000 Stories", Scope(channel="online", member=True))
    old = []
    members.attach(old, stores, dates, "2026-12-28", cache=tmp_path)
    assert not old


def test_netto_plus_requires_published_current_visible_unpersonalised_price():
    [row] = members.parse("netto-plus", netto(CARD), DAY)
    assert row["price"] == 2000 and row["qty"] == 99
    assert row["member"] and row["variants"] and row["codes"] == []
    assert row["ends"] == "2026-12-31"
    assert not members.parse("netto-plus", netto(CARD), "2027-01-01")
    for k, v in (
        ("currency", "EUR"),
        ("country", "no"),
        ("brand", "fotex"),
        ("title", "KitKat box"),
        ("price", 19),
        ("membershipOffer", False),
        ("personalizedOffer", True),
        ("hidePrice", True),
        ("packageDealId", "12"),
        ("offerState", "expired"),
        ("unitPriceText", "Pr. kg 2,02"),
    ):
        assert not members.parse("netto-plus", netto({**CARD, k: v}), DAY)
    assert not members.parse(
        "netto-plus", netto(CARD).replace("Kun med Netto+ appen", ""), DAY
    )


def test_no_retry_after_rate_limit(tmp_path):
    hits = []

    def visit(request):
        hits.append(str(request.url))
        return httpx.Response(429)

    with httpx.Client(transport=httpx.MockTransport(visit)) as client:
        with pytest.raises(httpx.HTTPStatusError):
            members.collect(client, "coop-member", tmp_path)
        members.collect(client, "coop-member", tmp_path)
    assert hits == [members.URLS["coop-member"]]


def test_coop_flyers_with_contradictory_member_rates_are_not_quotes():
    record = {
        "group": 1,
        "name": "1000 Stories",
        "desc": "75 cl. Literpris 105,33. Medlemspris",
        "valid_from": DAY,
        "valid_to": "2026-12-31",
        "price_status": "observed",
        "price_last_seen_at": DAY,
        "price": 99,
    }
    assert not supplement.make_row(record, DAY, "kvickly")
    assert supplement.make_row({**record, "price": 79}, DAY, "kvickly")
    assert supplement.contradicts_price("3 stk. Stk.-pris 6,33.", 0, "", 2500)
    assert not supplement.contradicts_price("3 stk. Stk.-pris 6,33.", 0, "", 1900)
    assert not supplement.contradicts_price("1-3 stk. Stk.-pris 6,33.", 0, "", 2500)
    assert not supplement.contradicts_price("Kg-pris maks. 99,90.", 200, "g", 1495)
