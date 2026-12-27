"""Small offline fixtures for full-lot drink pricing, packaging and identity."""

import json
import time
from itertools import permutations

import httpx
import pytest

import packs
import query
from market import Market, Scope
from pricing import same_code, units
from products import enrich
from sources import drinks, webshops
from sources.cache import save

DAY = "2026-12-27"


def page(link, attrs, body="", extra=""):
    return f'<link rel="canonical" href="{link}"><script type="application/ld+json">{json.dumps(attrs)}</script>{body}{extra}'


def product(name, sku, url, price=120, **terms):
    return {
        "@type": "Product",
        "name": name,
        "sku": sku,
        "offers": {
            "@type": "Offer",
            "priceCurrency": "DKK",
            "price": price,
            "availability": "https://schema.org/InStock",
            "url": url,
            "sku": sku,
            **terms,
        },
    }


def parse(shop, path, attrs, body="", extra=""):
    return list(
        drinks.rows(
            page(drinks.ORIGIN[shop] + path, attrs, body, extra), DAY, shop, path
        )
    )


def test_included_price_for_a_minimum_purchase_is_never_one_can():
    body = """
    <div class="product-container"><a class="product-container-image" href="https://justmore.dk/Pepsi-Max"></a>
    Pepsi Max 33cl dåse - pris inkl pant Bemærk at prisen er inkl. pant på 1 kr. inkl moms
    Min dste . køb: 24 dåser á 11,25 (inkl. moms)
    Min. køb: 24 dåser á 11,25 På lager: Levering 2-5 hverdage Varenr.: X123 Køb mere til kun: 10,00
    </div>"""

    def read(raw):
        return list(drinks.rows(raw, DAY, "justmore", "/sodavand"))

    (row,) = read(body)
    assert (
        row["price"] == 24600 and row["deposit"] == 2400 and row["minimumUnits"] == 24
    )
    assert row["qty"] == 7920 and row["listedUnitPrice"] == 1125 and row["codes"] == []
    assert row["container"] == "can"
    assert not read(body.replace("11,25", "9,95", 1))
    assert not read(body.replace("(inkl. moms)", "(ekskl. moms)"))
    assert not read(body.replace("På lager", "Udsolgt"))
    assert not read(body.replace("justmore.dk", "justmore.dk.example.org"))


def test_shopify_matching_offer_can_use_one_gtin_but_not_ambiguous_prices():
    path = "/products/monster-ultra-white-500ml"
    url = drinks.ORIGIN["koebogspar"] + path
    name = "Monster Ultra White 500ml (Inkl. pant)"
    body = f"""<h1>{name}</h1><p class="product__price">Almindelig pris 14,95 kr Enhedspris 29,90 kr</p>
        <script>Shopify.country = "DK"; Shopify.currency = {{"active":"DKK"}};</script>
        500 ml dåse (pris er inklusive 1 kr. pant)."""
    attrs = product(
        name, "123456789", url + "?variant=123456789", "14.95", gtin13="5060337508445"
    )

    def read(data, html=body, extra=""):
        return parse("koebogspar", path, data, html, extra)

    (row,) = read(attrs)
    assert (
        row["deposit"] == 100
        and row["price"] == 1395
        and row["h"] == [["20261227", 1395]]
    )
    assert row["codes"] == ["5060337508445"]
    assert row["container"] == "can"
    for key, value in (
        ("priceCurrency", "EUR"),
        ("priceValidUntil", "2026-12-26"),
        ("validFrom", "2026-12-28"),
        ("availability", "https://schema.org/OutOfStock"),
        ("priceSpecification", [{"valueAddedTaxIncluded": False}]),
        ("url", url + "?variant=123456788"),
    ):
        assert not read({**attrs, "offers": {**attrs["offers"], key: value}})
    assert not read(attrs, body.replace("1 kr. pant", "3 kr. pant"))
    assert not read({**attrs, "offers": [attrs["offers"], attrs["offers"]]})
    assert not read(
        attrs,
        extra=page(url, {**attrs, "offers": {**attrs["offers"], "price": "15.00"}}),
    )


def test_variants_keep_separate_trade_ids_and_explicit_zero_pant():
    path = "/24-x-monster-energy-ultra-50-cl/FP8765-4R.html"

    def variant(name, sku):
        link = drinks.ORIGIN["bodyman"] + "/24-x-monster-energy-ultra/" + sku + ".html"
        return dict(product(name, sku, link, 439), gtin13="5060337502290")

    white = variant("24 x Monster Energy Ultra, 50 cl, White", "FP8765-4")
    guava = variant("24 x Monster Ultra Vice Guava 500 ml", "FP8765-45")
    later = variant("24 x Monster Ultra Paradise 500 ml", "FP8765-12")
    later["offers"]["availability"] = "https://schema.org/PreOrder"
    broken = variant("24 x Monster Zero 50 cl", "FP877-99")
    broken["offers"]["sku"] = "FP8765-45"
    attrs = {"@type": "ProductGroup", "hasVariant": [white, guava, later, broken]}
    rows = parse("bodyman", path, attrs, "Dette produkt har ikke dansk pant. Pr. dåse.")
    enrich(rows)
    assert [(r["id"], r["family"]) for r in rows] == [
        ("bodyman-FP8765-4", "monster ultra white"),
        ("bodyman-FP8765-45", "monster ultra vice guava"),
    ]
    for r in rows:
        assert r["qty"] == 12000 and r["pieceSize"] == 500 and r["pieces"] == 24
        assert (
            r["codes"] == []
            and r["deposit"] == 0
            and r["depositSource"] == "no-dk-pant"
        )
    assert not packs.options(rows[:1], 8)
    assert packs.options(rows[:1], 24)[0]["deposit"] == 0
    assert parse("bodyman", path, white)[0].get("deposit") is None


def test_skafte_uses_case_total_and_pant_never_ex_vat_or_per_bottle():
    path = "/sodavand/pepsi-cola/pepsi-max-daase"
    body = """<h1>Pepsi Max Dåse 24x33cl</h1>
    Varenr: 4363 Antal: 24 stk. Indhold liter i alt: 7,92 l
    Pris pr. kasse uden moms: 195,20 kr. Pris pr. kasse med moms: 244,00 kr.
    Pant pr. dåse med moms: 1,00 kr. Pant i alt med moms: 24,00 kr."""
    attrs = product("Pepsi Max Dåse", "4363", drinks.ORIGIN["skafte"] + path, 244)

    def read(html):
        return parse("skafte", path, {"@graph": [attrs]}, html)

    (r,) = read(body)
    assert (r["price"], r["deposit"], r["pieces"], r["qty"]) == (24400, 2400, 24, 7920)
    for a, b in (
        ("244,00", "200,00"),
        ("7,92", "8,10"),
        ("24x", "12x"),
        ("4363", "4577"),
    ):
        assert not read(body.replace(a, b))
    assert not read(body + "Emballageafgift pr. kasse med moms: 3,30 kr.")


def test_local_pickup_includes_full_lot_and_only_visible_in_area(tmp_path):
    path = "/pepsi-max-24x33cl-pant/"
    title = "Pepsi Max (24x33cl) + pant"
    body = f"""<div class="summary"><h1>{title}</h1>
        <p class="price">120,00 kr. inkl. moms</p>24 stk. x 33 cl
        Pant tillæg pr. ramme 24 kr. inkl. moms Dåse Sodavand</div>"""
    attrs = product(title + " - MX Eventudlejning", "", drinks.ORIGIN["mxevent"] + path)
    data = parse("mxevent", path, attrs, body)
    assert not parse("mxevent", path, attrs, body.replace("24 kr.", "? kr."))
    save(drinks.destination(tmp_path, "mxevent", path), data)
    rows, stores, dates, areas = [], {}, {}, {}
    webshops.attach(rows, stores, dates, DAY, tmp_path, areas=areas)
    (r,) = rows
    assert (r["price"], r["deposit"], r["qty"], r["container"]) == (
        12000,
        2400,
        7920,
        "can",
    )
    assert r["preorder"] and r["area"] == "kobenhavn" and "Glostrup" in r["branch"]
    assert Scope(area="kobenhavn").includes(r) and not Scope().includes(r)


def test_fadoel_uses_case_not_misleading_single_sku():
    path = "/vare/pepsi-max/"
    attrs = product("Pepsi Max", " 29229", drinks.ORIGIN["fadoelslageret"] + path, 195)
    body = """<div class="summary"><h1>Pepsi Max</h1>
        Indhold: 33 cl. pr. dåse Antal: 24 stk. BESTILLINGSVARE
        Denne vare tillægges pant på 24,00.- DKK
        <p class="price">195,00 Kr. ( 156,00 ekskl. moms )</p></div>"""
    (r,) = parse("fadoelslageret", path, attrs, body)
    assert r["id"] == "fadoelslageret-29229" and r["preorder"]
    assert r["price"] == 19500 and r["deposit"] == 2400 and r["codes"] == []
    assert not parse("fadoelslageret", path, attrs, body.replace("195,00", "156,00"))


def test_collect_bounds_disallows_redirects_caches_out_of_stock_and_backs_off(
    tmp_path, monkeypatch
):
    visits = []

    def mock(req):
        visits.append(str(req.url))
        if len(visits) == 1:
            return httpx.Response(200, text="<p>Udsolgt</p>")
        return httpx.Response(429, headers={"Retry-After": "200000"})

    monkeypatch.setattr(drinks.time, "sleep", lambda n: None)
    shop = "mxevent"
    paths = drinks.PAGES[shop]
    dest = drinks.destination(tmp_path, shop, paths[0])
    before = time.time()
    with httpx.Client(
        transport=httpx.MockTransport(mock), follow_redirects=True
    ) as client:
        with pytest.raises(httpx.HTTPStatusError):
            drinks.collect(client, shop, tmp_path)
        drinks.collect(client, shop, tmp_path)
    assert json.loads(dest.read_bytes()) == []
    assert float((tmp_path / "mxevent-backoff.json").read_text()) >= before + 200000
    assert visits == [drinks.ORIGIN[shop] + path for path in paths[:2]]


def drink(store, name, price, n, code, **attributes):
    return {
        **webshops.row(
            store, code, name, DAY, price, 0, "", "", 330 * n, "ml", "direct"
        ),
        "codes": [code],
        "pieces": n,
        "pieceSize": 330,
        **attributes,
    }


def test_label_rate_is_independent_of_platform_specific_pant():
    rows = [
        drink(
            "wolt",
            "Pepsi Max 12-pak (PET)",
            9500,
            12,
            "5741000175897",
            source="wolt",
            deposit=1200,
        ),
        drink("bilkatogo", "Pepsi Max", 7200, 12, "5741000175897"),
        drink("nemlig", "Pepsi Max", 14000, 24, "5741000159149"),
        drink("fotex", "Pepsi Max", 900, 1, "5741000158432"),
        drink("other", "Pepsi Max", 800, 1, "5741000159149"),
    ]
    enrich(rows)
    wolt, bilka, nemlig, can, other = rows
    assert wolt["deposit"] == 1200 and wolt["expectedDeposit"] == 1800
    assert bilka["deposit"] == 1800 and bilka["depositSource"] == "pant-rate"
    assert (
        bilka["container"] == "bottle"
        and can["container"] == "can"
        and can["deposit"] == 100
    )
    assert "deposit" not in other and "deposit" not in nemlig and nemlig["sizeConflict"]


def test_container_match_from_gtin_is_order_independent_and_quantities_are_strict():
    a = drink("a", "Pepsi Max", 900, 1, "5741000119020")
    b = drink("b", "Pepsi Max Dåse", 850, 1, "5741000119020", qty=0, unit="")
    for permutation in permutations([a, b]):
        rows = [r.copy() for r in permutation]
        enrich(rows)
        assert all(r["container"] == "can" for r in rows)
    c = drink("c", "Pepsi Max 24 stk", 9999, 24, "5741000159149")
    d = drink("d", "Pepsi Max 24 dåser", 8000, 24, "5741000139769")
    enrich([c, d])
    assert c["deposit"] == 3600 and c["container"] == "bottle"
    assert units(c, 24, "can") is None and units(d, 24, "bottle") is None
    assert units(c, 25, "bottle") == 2 and units(d, 24, "can") == 1
    assert not same_code(c, dict(c, container="can"))
    db = Market(
        {
            "day": DAY,
            "stores": {"c": "C", "d": "D"},
            "dates": {"c": DAY, "d": DAY},
            "items": [c, d],
            "upcoming": [],
        },
        DAY,
    )
    for word, label, product in [("flasker", "bottle", c), ("dåser", "can", d)]:
        q = f"24 {word} Pepsi Max 33 cl"
        spec = query.parse(q)
        assert spec and spec.qty == 7920 and spec.container == label
        assert [x["id"] for x in db.search(q)] == [product["id"]]
        result = packs.comparison(db, d, 24, Scope(), container=label)
        assert result and [p["store"] for p in result["plans"]] == [product["store"]]
        assert (
            result["product_path"]
            == "/?item=" + d["id"] + "&pieces=24&container=" + label
        )
    assert len(db.search("Pepsi Max 24-pak")) == 2
