"""Public Danish pantry and drinks shelves. One page per selected department."""

import json
import re
import time
from datetime import date, timedelta

from bs4 import BeautifulSoup

from products import fold, global_code, measure, ore
from sources.cache import save
from sources.grocers import collect_pages, dkk, text
from sources.webshops import CACHE, row, today

BEVCO = "https://www.bevco.dk"
JWARE = "https://jware.dk"
SARTORVET = "https://www.sartorvet.com"
BEVCO_SHELVES = ("vodka", "gin", "kaffe")
JWARE_SHELVES = (
    "ris",
    "pasta",
    "konserves",
    "nudler",
    "toervarer",
    "krydderier",
    "olivenolie",
    "honning",
    "syltetoej",
)
SARTORVET_SHELVES = (
    "dagligvarer/kolonial",
    "dagligvarer/kolonial/konserves",
    "dagligvarer/kolonial/konserves/konserveret-frugt-gront/asparges",
)


def attr(card, selector, name):
    node = card.select_one(selector)
    return str(node.get(name) or "") if node else ""


def bevco_rows(html, stamp):
    for card in BeautifulSoup(html, "html.parser").select("#product-grid product-card"):
        title = card.select_one("a.product-card-title")
        stock = text(card.select_one(".product-inventory-notice--text"))
        if not title or stock not in ("På lager", "Få på lager"):
            continue
        link = str(title.get("href") or "")
        sku = attr(card, ".product-card-quantity-selector-container", "data-variant-id")
        if not re.fullmatch(
            r"/collections/([a-z0-9-]+)/products/[a-z0-9-]+", link
        ) or not re.fullmatch(r"\d{7,18}", sku):
            continue
        if link.split("/")[2] not in BEVCO_SHELVES:
            continue
        price = dkk(text(card.select_one(".price ins .amount")))
        before = dkk(text(card.select_one(".price del .amount")))
        name = " · ".join(
            filter(None, [text(title), text(card.select_one(".product-card-subtitle"))])
        )
        qty, unit = measure(name)
        if not price or not qty or ("kaffe" not in link.split("/")[2] and unit != "ml"):
            continue
        # Some coffee cards display a price per 100 g labelled as per litre.
        # Always calculate from the labelled pack. Skip case discounts.
        detail = text(card.select_one(".price-per-unit"))
        if re.search(r"stk|kasse|pakke", detail, re.IGNORECASE):
            continue
        if unit == "ml" and detail:
            litre = dkk(detail.split(" / ")[0])
            if not litre or abs(price * 1000 / qty - litre) > 2:
                continue
        image = attr(card, "img[data-srcset]", "data-srcset").split(" ")[0]
        if image.startswith("//www.bevco.dk/cdn/shop/"):
            image = "https:" + image
        else:
            image = None
        yield row(
            "bevco",
            sku,
            name,
            stamp,
            price,
            before,
            BEVCO + link + "?variant=" + sku,
            image,
            qty,
            unit,
            "direct",
        )


def jware_rows(html, stamp):
    cards = BeautifulSoup(html, "html.parser").select(
        ".product-small.product.instock.purchasable.product-type-simple"
    )
    for card in cards:
        link = card.select_one(".woocommerce-loop-product__title a[href]")
        if not link:
            continue
        url = str(link["href"])
        sku = attr(card, ".add_to_cart_button[data-product_id]", "data-product_id")
        if (
            not re.fullmatch(r"https://jware\.dk/produkt/[a-z0-9%-]+/", url)
            or not re.fullmatch(r"\d{3,10}", sku)
            or "post-" + sku not in card.get_attribute_list("class")
        ):
            continue
        name = text(link)
        qty, unit = measure(name)
        if not name or not qty:
            continue
        box = card.select_one(".price")
        if not box:
            continue
        sale = box.select_one("ins")
        current = (sale or box).select(".amount")
        if (
            len(current) != 1
            or text(current[0].select_one(".woocommerce-Price-currencySymbol")) != "DKK"
        ):
            continue
        price = dkk(text(current[0]))
        if not price:
            continue
        previous = dkk(text(box.select_one("del .amount")))
        image = attr(card, "img[data-src]", "data-src") or attr(card, "img", "src")
        if not image.startswith(JWARE + "/wp-content/uploads/"):
            image = None
        yield row(
            "jware", sku, name, stamp, price, previous, url, image, qty, unit, "direct"
        )


def sartorvet_rows(html, stamp):
    for card in BeautifulSoup(html, "html.parser").select("li.product-item"):
        # Business, retail and ex-VAT prices can all appear on the same card.
        link = card.select_one("a.product-item-link[href]")
        box = card.select_one(".price-box[data-product-id]")
        if (
            not box
            or not link
            or text(card.select_one(".restricted-wrapper"))
            or not card.select_one("button.action.tocart:not([disabled])")
            or attr(card, "input[name=qty]", "value") != "1"
        ):
            continue
        url = str(link["href"])
        sku = str(box["data-product-id"])
        name = text(link)
        if (
            not name
            or not re.fullmatch(r"\d{2,10}", sku)
            or sku != attr(card, "input[name=product]", "value")
            or not re.fullmatch(r"https://www\.sartorvet\.com/[a-z0-9_-]+\.html", url)
        ):
            continue
        active = box.select('.price-including-tax[data-price-type="finalPrice"]')
        if len(active) != 1:
            continue
        value = str(active[0].get("data-price-amount") or "")
        price = dkk(text(active[0]))
        if (
            not price
            or not re.fullmatch(r"\d+(?:\.\d+)?", value)
            or price != ore(value)
        ):
            continue
        previous = dkk(text(box.select_one(".old-price .price-including-tax")))
        image = attr(card, "img.product-image-photo", "src")
        if not image.startswith(SARTORVET + "/media/catalog/product/"):
            image = None
        qty, unit = measure(name)
        result = row(
            "sartorvet",
            sku,
            name,
            stamp,
            price,
            previous,
            url,
            image,
            qty,
            unit,
            "direct",
        )
        candidate = attr(card, "form[data-product-sku]", "data-product-sku")
        slug = re.match(r"(\d{8,14})-", url.split("/")[-1])
        if global_code(candidate) and (not slug or slug[1] == candidate):
            result["possibleCodes"] = [candidate]
        yield result


def collect_bevco(client, cache=CACHE):
    collect_pages(
        client,
        "bevco",
        [(s, BEVCO + "/collections/" + s) for s in BEVCO_SHELVES],
        bevco_rows,
        cache,
        delay=15,
    )


def collect_jware(client, cache=CACHE):
    collect_pages(
        client,
        "jware",
        [
            (s, JWARE + "/produkter/online-supermarked/" + s + "/")
            for s in JWARE_SHELVES
        ],
        jware_rows,
        cache,
    )


def collect_sartorvet(client, cache=CACHE):
    collect_pages(
        client,
        "sartorvet",
        [(s, SARTORVET + "/" + s + ".html") for s in SARTORVET_SHELVES],
        sartorvet_rows,
        cache,
        delay=15,
    )
    collect_labels(client, today(), cache)


def product_code(card, html):
    """Only trust a SKU as a barcode when the same product's GTIN agrees."""
    doc = BeautifulSoup(html, "html.parser")
    key = attr(doc, "#product_addtocart_form", "data-product-sku")
    if not global_code(key) or [key] != card.get("possibleCodes"):
        return None
    labels = set()
    for tag in doc.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(tag.get_text())
        except ValueError:
            return None
        if not isinstance(data, dict) or data.get("@type") != "Product":
            continue
        offer = data.get("offers")
        if (
            data.get("@id") == card["link"]
            and isinstance(offer, dict)
            and offer.get("url") == card["link"]
            and offer.get("priceCurrency") == "DKK"
            and fold(data.get("name") or "") == fold(card["name"])
        ):
            if data.get("sku") != key or data.get("gtin") != key:
                return None
            labels.add(key)
    return key if len(labels) == 1 else None


def identity_path(cache):
    return cache / "sartorvet-identity.json"


def records(cache):
    path = identity_path(cache)
    return json.loads(path.read_bytes()) if path.exists() else {"labels": {}}


def recent(labels, card, day):
    prior = labels.get(card["id"])
    cutoff = (date.fromisoformat(day) - timedelta(days=90)).isoformat()
    return (
        prior
        if (
            prior
            and prior["link"] == card["link"]
            and prior["name"] == card["name"]
            and prior["sku"] == card["possibleCodes"][0]
            and cutoff <= prior["day"] <= day
        )
        else None
    )


def label_record(card, day, html):
    return {
        "link": card["link"],
        "name": card["name"],
        "day": day,
        "sku": card["possibleCodes"][0],
        "code": product_code(card, html),
    }


def collect_labels(client, day, cache=CACHE):
    # Rotate through a few shelf labels. A shopping request cannot trigger this.
    pause = cache / "sartorvet" / "pause-until"
    if pause.exists() and float(pause.read_text()) > time.time():
        return
    data = records(cache)
    if data.get("day") != day:
        data.update(day=day, attempts=0)
    labels = data["labels"]
    pending = {}
    for path in (cache / "sartorvet").glob("*.json"):
        for card in json.loads(path.read_bytes()):
            if (
                card.get("possibleCodes")
                and card.get("sourceDay") == day
                and re.fullmatch(
                    r"https://www\.sartorvet\.com/[a-z0-9_-]+\.html", card["link"]
                )
                and not recent(labels, card, day)
            ):
                pending[card["id"]] = card

    def priority(card):
        rank = next(
            (
                k
                for k, w in enumerate(
                    (
                        "aspargessnit",
                        "kaffe",
                        "hvedemel",
                        "havregryn",
                        "asparges",
                        "sukker",
                    )
                )
                if w in fold(card["name"])
            ),
            100,
        )
        return rank, card["id"]

    for card in sorted(pending.values(), key=priority)[: max(0, 1 - data["attempts"])]:
        time.sleep(15)
        data["attempts"] += 1
        save(identity_path(cache), data)
        res = client.get(card["link"], follow_redirects=False)
        if res.status_code in {403, 429}:
            save(pause, str(time.time() + 48 * 3600))
        if res.status_code not in {404, 410}:
            res.raise_for_status()
        labels[card["id"]] = label_record(
            card, day, res.content if res.is_success else ""
        )
        save(identity_path(cache), data)
        print(
            "Sartorvet",
            card["id"],
            "matched" if labels[card["id"]]["code"] else "unknown",
            flush=True,
        )


def attach(items, day, cache=CACHE):
    labels = records(cache)["labels"]
    for card in items:
        if card["store"] != "sartorvet" or not card.get("possibleCodes"):
            continue
        info = recent(labels, card, day)
        if info:
            card.pop("possibleCodes")
            if global_code(info["code"]) and info["code"] == info["sku"]:
                card.update(
                    codes=[info["code"]],
                    codeObserved=info["day"],
                    codeSource="sartorvet-product",
                )
