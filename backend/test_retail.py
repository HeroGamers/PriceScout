import json

import httpx
import pytest

from products import enrich
from sources import retail
from sources.cache import save

DAY = "2026-12-27"
ASPARAGUS = """
<li class="product-item">
  <a class="product-item-link" href="https://www.sartorvet.com/aspargessnit-first-price.html">
    Aspargessnit First Price
  </a>
  <div class="restricted-wrapper"></div>
  <div class="price-box" data-product-id="21122">
    <span class="price-wrapper" data-price-type="erhvervPrice" data-price-amount="13.95">13,95 kr.</span>
    <span class="price-including-tax" data-price-type="finalPrice" data-price-amount="17.500001">17,50 kr.</span>
    <span class="price-excluding-tax" data-price-type="basePrice" data-price-amount="14">14,00 kr.</span>
  </div>
  <form data-product-sku="7311041075838">
    <input name="product" value="21122"><input name="qty" value="1">
    <button class="action tocart">Læg i kurv</button>
  </form>
</li>"""


def test_consumer_prices_and_proof_before_barcode_matching(tmp_path):
    [item] = retail.sartorvet_rows(ASPARAGUS, DAY)
    assert item["price"] == 1750 and item["codes"] == [] and item["online"]
    assert item["possibleCodes"] == ["7311041075838"]
    for bad in (
        ASPARAGUS.replace("price-including-tax", "missing"),
        ASPARAGUS.replace("17,50", "14,00"),
        ASPARAGUS.replace("<button ", "<button disabled "),
        ASPARAGUS.replace('name="qty" value="1"', 'name="qty" value="12"'),
        ASPARAGUS.replace(
            'restricted-wrapper">', 'restricted-wrapper">Begrænset levering'
        ),
    ):
        assert not list(retail.sartorvet_rows(bad, DAY))
    [conflict] = retail.sartorvet_rows(
        ASPARAGUS.replace("/aspargessnit", "/5741600702561-aspargessnit"), DAY
    )
    assert not conflict.get("possibleCodes")
    code = "7311041075838"
    metadata = {
        "@id": item["link"],
        "@type": "Product",
        "name": item["name"],
        "sku": code,
        "gtin": code,
        "offers": {"url": item["link"], "priceCurrency": "DKK"},
    }

    def encoded(data):
        return f'<form id="product_addtocart_form" data-product-sku="{code}"></form><script type="application/ld+json">{json.dumps(data)}</script>'

    for other in (
        {"gtin": "5741600702561"},
        {"@id": "other"},
        {"name": "Andet produkt"},
        {"sku": "other"},
    ):
        assert not retail.product_code(item, encoded({**metadata, **other}))
    saved = retail.label_record(item, DAY, encoded(metadata))
    assert saved["code"] == code
    save(retail.identity_path(tmp_path), {"labels": {item["id"]: saved}})
    retail.attach([item], "2027-04-04", tmp_path)
    assert item["codes"] == []
    retail.attach([item], DAY, tmp_path)
    enrich([item])
    assert item["codes"] == [code] and not item.get("possibleCodes")
    assert item["kind"] == "asparagus-tips"
    assert item["totalWeightG"] == 430 and item["weightBasis"] == "unknown"
    assert not item["qty"]


def test_retail_rate_limit_applies_to_all_pages_and_survives_restart(
    tmp_path, monkeypatch
):
    attempted = []
    waits = []

    def limited(request):
        attempted.append(request.url)
        return httpx.Response(429)

    monkeypatch.setattr(retail.time, "sleep", waits.append)
    with httpx.Client(transport=httpx.MockTransport(limited)) as client:
        with pytest.raises(httpx.HTTPStatusError):
            retail.collect_sartorvet(client, tmp_path)
        retail.collect_sartorvet(client, tmp_path)
    assert len(attempted) == 1 and waits == [15]


def test_food_shelf_requires_available_fixed_price_in_kroner():
    html = """
    <div class="product-small product instock purchasable product-type-simple post-1234">
       <p class="woocommerce-loop-product__title"><a href="https://jware.dk/produkt/ris/">Basmati Ris 2 kg</a></p>
       <span class="price"><del><span class="amount">75,00 DKK</span></del>
       <ins><span class="amount">55,00 <span class="woocommerce-Price-currencySymbol">DKK</span></span></ins></span>
       <a class="add_to_cart_button" data-product_id="1234"></a>
    </div>"""
    [item] = retail.jware_rows(html, DAY)
    assert (
        item["price"] == 5500
        and item["qty"] == 2000
        and item["sale"]
        and item["online"]
    )
    for bad in (
        html.replace("instock", "outofstock"),
        html.replace("DKK", "EUR"),
        html.replace("post-1234", "post-4444"),
        html.replace("2 kg", ""),
    ):
        assert not list(retail.jware_rows(bad, DAY))


def test_bevco_recomputes_unit_prices_and_separates_pack_rates():
    html = """
    <ul id="product-grid"><product-card>
      <a class="product-card-title" href="/collections/vodka/products/smirnoff-red-vodka-10491">Smirnoff Red Vodka</a>
      <p class="product-card-subtitle">37,5% 70 cl.</p>
      <span class="price"><ins><span class="amount">125,00 kr</span></ins></span>
      <div class="price-per-unit">178,57 kr / pr. Ltr.</div>
      <div class="product-inventory-notice--text">På lager</div>
      <div class="product-card-quantity-selector-container" data-variant-id="50236888285541"></div>
    </product-card></ul>"""
    [item] = retail.bevco_rows(html, DAY)
    assert item["price"] == 12500 and item["qty"] == 700 and item["unit"] == "ml"
    for bad in (
        html.replace("178,57", "15,00"),
        html.replace("På lager", "Udsolgt"),
        html.replace("178,57 kr", "24 stk"),
        html.replace("vodka/products", "sodavand/products"),
    ):
        assert not list(retail.bevco_rows(bad, DAY))
    coffee = (
        html.replace("vodka", "kaffe")
        .replace("Smirnoff Red Vodka", "Instant kaffe")
        .replace("37,5% 70 cl.", "250 gr.")
    )
    [item] = retail.bevco_rows(coffee, DAY)
    assert item["qty"] == 250 and item["unit"] == "g" and not item.get("rate")
