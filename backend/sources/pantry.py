"""Public Danish grocery shelves, limited to specified food categories.

Only parse a priced, individually specified article. Product numbers identify
listings within a shop. Never treat a manufacturer's part number, cart ID,
product URL or numeric SKU as a barcode.
"""

import re
from functools import partial

from bs4 import BeautifulSoup

from products import measure
from sources.grocers import collect_pages, dkk, text
from sources.retail import attr
from sources.webshops import CACHE, row

CHINESE = "denkinesiskekoebmand"
SAIGON = "saigonmarked"
VIETNAM = "vietnamsupermarked"
DEPARTMENTS = {
    "pandasia": (
        "ris/jasmin-ris",
        "ris/basmatiris",
        "ris/sushi-ris",
        "nudler/risnudler",
        "nudler/instant-nudler-kopnudler",
        "konserves/kokosmaelk",
        "toervarer/boenner-og-baelgfrugter",
        "soja-dressing-og-saucer/sojasauce",
    ),
    "wakuwaku": (
        "dagligvarer/ris",
        "dagligvarer/nudler-dagligvarer/instant-nudler",
        "dagligvarer/nudler-dagligvarer/ramen-nudler",
        "dagligvarer/nudler-dagligvarer/udon-nudler",
        "dagligvarer/konserves",
        "dagligvarer/mel",
        "saucer-olie/soja-sauce",
        "saucer-olie/olie",
    ),
    VIETNAM: (
        "asiatiske-ris",
        "asiatiske-ris/jasmin-ris",
        "asiatiske-ris/basmati-ris",
        "kokosmaelk-cream-og-pulver",
        "asiatiske-nudler/instant-nudler",
        "asiatiske-nudler/risnudler",
        "mel-stivelse-og-panko",
        "asiatisk-sauce/soja-sauce",
    ),
    CHINESE: (
        "ris",
        "ris/jasminris",
        "ris/basmatiris",
        "nudler/ris-nudler",
        "nudler/instant-nudler",
        "konserves/kokosmaelk",
        "krydderier/soyasauce",
        "krydderier/olie-og-eddike",
    ),
    # One page already has about 200 items. Do not follow category pages.
    SAIGON: ("dagligvarer",),
    "smau": (
        "toervarer",
        "krydderier-saucer",
    ),
}


def origin(shop):
    return "https://" + ("www." if shop == CHINESE else "") + shop + ".dk"


def shelf(shop, key):
    if shop == CHINESE:
        return origin(shop) + "/" + key
    if shop == SAIGON:
        return origin(shop) + "/collections/" + key
    return (
        origin(shop)
        + ("/kategori/" if shop == "wakuwaku" else "/vare-kategori/")
        + key
        + "/"
    )


def woocommerce(shop, doc):
    selector = ".product.instock.purchasable.product-type-simple:not(.outofstock)"
    for card in doc.select(selector):
        if shop == "smau":
            # A local web catalogue in Aarhus. This shop has no cart buttons.
            sku = str(card.get("data-id", ""))
            title = card.select_one("h3.wd-entities-title a[href]")
            url = str(title.get("href", "")) if title else ""
        else:
            title = card.select_one(".woocommerce-loop-product__title")
            url = attr(card, "a.woocommerce-loop-product__link", "href")
            sku = attr(
                card,
                ".product_type_simple[data-quantity='1']:not([disabled])",
                "data-product_id",
            )
        if not re.fullmatch(
            r"\d{2,10}", sku
        ) or "post-" + sku not in card.get_attribute_list("class"):
            continue
        slug = url.removeprefix(origin(shop))
        pattern = (
            r"/produkter/(?:[A-Za-z0-9%-]+/)+"
            if shop == VIETNAM
            else r"/vare/[A-Za-z0-9%-]+/"
        )
        if not re.fullmatch(pattern, slug) or not url.startswith(origin(shop) + "/"):
            continue
        box = card.select_one(".price")
        if not title or not box or len(card.select(".price")) != 1:
            continue
        if (
            shop == VIETNAM
            and text(box.select_one(".woocommerce-price-suffix"))
            .lower()
            .replace(" ", "")
            != "inkl.moms"
        ):
            continue
        sale = box.select_one("ins")
        current = (sale or box).select(".amount")
        if (
            len(current) != 1
            or text(current[0].select_one(".woocommerce-Price-currencySymbol")) != "kr."
        ):
            continue
        old = dkk(text(box.select_one("del .amount")))
        if (sale and not old) or (not sale and box.select_one("del")):
            continue
        image = attr(card, "img[data-src]", "data-src") or attr(card, "img", "src")
        if not image.startswith(origin(shop) + "/wp-content/uploads/"):
            image = None
        yield sku, text(title), dkk(text(current[0])), old, url, image


def chinese(doc):
    for card in doc.select(
        'article.js-product-miniature[data-id-product-attribute="0"]'
    ):
        sku = str(card.get("data-id-product", ""))
        title = card.select_one("a.card__name[href]")
        if (
            not title
            or not re.fullmatch(r"\d{1,9}", sku)
            or not card.select_one(".card__buy .card__add:not([disabled])")
            or attr(card, 'input[name="id_product"]', "value") != sku
            or attr(card, 'input[name="qty"]', "value") != "1"
        ):
            continue
        url = str(title["href"])
        if not re.fullmatch(
            re.escape(origin(CHINESE))
            + r"/[a-z0-9-]+/"
            + sku
            + r"-[a-zA-Z0-9%-]+\.html",
            url,
        ):
            continue
        box = card.select_one(".price")
        if not box or len(box.select("b")) != 1:
            continue
        price = text(box.select_one("b"))
        if not price.endswith(" kr.") or text(box) != price:
            continue
        image = attr(card, "img.card__img", "src")
        if not image.startswith(origin(CHINESE) + "/"):
            image = None
        yield sku, text(title), dkk(price), 0, url, image


def saigon(doc):
    for card in doc.select(".single-product-wrap"):
        button = card.select_one("a.ajax-cart-btn[data-product-id]:not([disabled])")
        if (
            not button
            or text(button) != "Tilføj"
            or card.select_one(".sold-out,.soldout,.unavailable")
        ):
            continue
        sku = str(button["data-product-id"])
        if (
            not re.fullmatch(r"[0-9]{10,18}", sku)
            or attr(card, 'input[name="quantity"]', "value") != "1"
        ):
            continue
        title = card.select_one(".product-title a[href]")
        if not title or len(card.select(".product-title a[href]")) != 1:
            continue
        match = re.fullmatch(
            r"/collections/([a-z0-9-]+)/products/([a-z0-9-]+)", str(title["href"])
        )
        if not match or match[1] not in DEPARTMENTS[SAIGON]:
            continue
        url = origin(SAIGON) + "/products/" + match[2]
        price = text(card.select_one(".price-box .new-price"))
        if not price.endswith(" kr") or text(card.select_one(".price-box")) != price:
            continue
        image = attr(card, "img.img1", "data-src")
        image = (
            "https:" + image
            if image.startswith("//saigonmarked.dk/cdn/shop/")
            else None
        )
        yield sku, text(title), dkk(price), 0, url, image


def rows(html, stamp, *, shop):
    doc = BeautifulSoup(html, "html.parser")
    if shop == CHINESE:
        cards = chinese(doc)
    elif shop == SAIGON:
        cards = saigon(doc)
    else:
        cards = woocommerce(shop, doc)
    for sku, name, price, old, url, image in cards:
        if (
            not price
            or not name
            or re.search(
                r"\budsolgt|variabel|\bca\.? |\bpant\b|\bvælg|pr\.?(?: |/)(?:kg|liter)|\b(?:g|ml|kg)\s*[x×]\s*\d|\d\s*(?:g|ml|kg)\s*[x×]\s*\d",
                name,
                re.IGNORECASE,
            )
        ):
            continue
        qty, unit = measure(name)
        if qty:
            yield row(
                shop, sku, name, stamp, price, old, url, image, qty, unit, "direct"
            )


def collect(client, shop, cache=CACHE):
    pages = [(key, shelf(shop, key)) for key in DEPARTMENTS[shop]]
    collect_pages(
        client,
        shop,
        pages,
        partial(rows, shop=shop),
        cache,
        delay=11 if shop == "pandasia" else 7,
    )
