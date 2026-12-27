"""Small public card fixtures. Prices and selectors are independent of live sites."""

import json

import httpx
import pytest

from sources import pantry, webshops
from sources.cache import save

DAY = "2026-12-27"

SIMPLE = """
<li class="product instock purchasable product-type-simple post-123">
<a class="woocommerce-loop-product__link" href="https://pandasia.dk/vare/ris/">
<h2 class="woocommerce-loop-product__title">Jasminris 1kg</h2></a>
<span class="price">
 <del><span class="amount">45,00 <span class="woocommerce-Price-currencySymbol">kr.</span></span></del>
 <ins><span class="amount">37,00 <span class="woocommerce-Price-currencySymbol">kr.</span></span></ins>
</span>
<button class="product_type_simple" data-product_id="123" data-quantity="1">Tilføj til kurv</button>
</li>"""
LOCAL = """
<div class="wd-product product instock purchasable product-type-simple post-12788" data-id="12788">
<h3 class="wd-entities-title"><a href="https://smau.dk/vare/basmati-ris-1-kg/">Basmati ris 1 kg</a></h3>
<span class="price"><span class="amount">48,95&nbsp;<span class="woocommerce-Price-currencySymbol">kr.</span></span></span>
</div>"""
MULTI = """
<div class="single-product-wrap">
<div class="product-title"><a href="/collections/dagligvarer/products/yum-yum">Yum Yum nudler 30x70g</a></div>
<div class="price-box"><span class="new-price">121,00 kr</span></div>
<a class="ajax-cart-btn" data-product-id="5741000123676">Tilføj</a>
<input name="quantity" value="1">
</div>"""
CHINESE_SHOP = """
<article class="js-product-miniature" data-id-product="841" data-id-product-attribute="0">
 <a href="https://www.denkinesiskekoebmand.dk/ris/841-sushiris.html" class="card__name">Sushiris 10kg</a>
 <div class="price"><b>499,00 kr.</b></div>
 <div class="card__buy"><input name="id_product" value="841">
 <input name="qty" value="1"><button class="card__add">Køb</button></div>
</article>"""


def parse(shop, html):
    return list(pantry.rows(html, DAY, shop=shop))


def test_taxed_in_stock_food_and_no_cart_or_sku_assumptions():
    [item] = parse("pandasia", SIMPLE)
    assert item["sale"] and item["price"] == 3700
    assert (item["qty"], item["unit"]) == (1000, "g")
    assert item["id"] == "pandasia-123" and item["online"] and not item["codes"]
    for a, b in (
        ("kr.", "€"),
        ("post-123", "post-124"),
        ("instock", "outofstock"),
        ("1kg", "1-2 kg"),
        ("1kg", "ca. 1 kg"),
        ("1kg", "1 kg x 2"),
        ("pandasia.dk", "pandasia.dk.example.org"),
        ('data-quantity="1"', 'data-quantity="2"'),
        ("button class", "button disabled class"),
        ("product-type-simple", "product-type-variable"),
    ):
        assert not parse("pandasia", SIMPLE.replace(a, b))
    vietnam = SIMPLE.replace(
        "pandasia.dk/vare/", "vietnamsupermarked.dk/produkter/ris/"
    )
    assert not parse(pantry.VIETNAM, vietnam)
    assert parse(
        pantry.VIETNAM,
        vietnam.replace(
            "</ins>", '</ins><small class="woocommerce-price-suffix">Inkl.moms</small>'
        ),
    )


def test_larger_bags_require_one_clear_pack_and_price():
    [bag] = parse(pantry.CHINESE, CHINESE_SHOP)
    assert bag["qty"] == 10000 and bag["price"] == 49900
    assert not parse(
        pantry.CHINESE, CHINESE_SHOP.replace('attribute="0"', 'attribute="4"')
    )
    assert not parse(
        pantry.CHINESE, CHINESE_SHOP.replace("<button", "<button disabled")
    )
    assert not parse(pantry.CHINESE, CHINESE_SHOP.replace("<b>", "Fra <b>"))
    [carton] = parse(pantry.SAIGON, MULTI)
    assert carton["price"] == 12100 and carton["qty"] == 2100 and carton["codes"] == []
    assert carton["link"] == "https://saigonmarked.dk/products/yum-yum"
    assert not parse(pantry.SAIGON, MULTI.replace("Tilføj", "Udsolgt"))
    assert not parse(pantry.SAIGON, MULTI.replace("dagligvarer", "kaffemaskiner"))


def test_local_catalogue_never_appears_outside_aarhus(tmp_path):
    [item] = parse("smau", LOCAL)
    assert item["price"] == 4895
    save(tmp_path / "smau" / "ris.json", [item])
    items, stores, dates, areas = [], {}, {}, {}
    webshops.attach(items, stores, dates, DAY, tmp_path)
    assert not items and not stores
    webshops.attach(items, stores, dates, DAY, tmp_path, areas=areas)
    assert items[0]["area"] == "aarhus"
    assert areas["aarhus"]["branches"]["smau"] == items[0]["branch"]
    assert items[0]["online"]


def test_only_first_pages_are_fetched_and_throttle_stops_a_source(
    tmp_path, monkeypatch
):
    visits = []
    pauses = []

    def visit(request):
        visits.append(str(request.url))
        return (
            httpx.Response(200, text=SIMPLE)
            if len(visits) == 1
            else httpx.Response(429)
        )

    monkeypatch.setattr("sources.grocers.time.sleep", pauses.append)
    with httpx.Client(transport=httpx.MockTransport(visit)) as client:
        with pytest.raises(httpx.HTTPStatusError):
            pantry.collect(client, "pandasia", tmp_path)
        pantry.collect(client, "pandasia", tmp_path)
    assert len(visits) == 2 and all("/vare-kategori/ris/" in url for url in visits)
    assert pauses == [11, 11]
    rows = json.loads((tmp_path / "pandasia" / "ris-jasmin-ris.json").read_bytes())
    assert len(rows) == 1 and rows[0]["price"] == 3700
