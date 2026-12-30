"""Crawler-readable previews for public links, independent of browser state."""

import re
from html import escape
from urllib.parse import urlencode


def metadata(origin, params, public_market):
    title = "PriceScout · Compare prices for everyday goods"
    description = (
        "Search and compare prices for everyday goods across stores. "
        "Check price history, see upcoming deals and find the cheapest store for your shopping list."
    )
    url = origin + "/"
    for kind in ("product", "item"):
        key = params.get(kind, "")
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,119}", key):
            continue
        index = public_market()
        if kind == "product":
            rows = index.products.get(key)
            if not rows:
                continue
            row = next((r for r in rows if r.get("productName")), rows[0])
            name = row.get("productName") or row["name"]
            description = "Compare prices across stores, explore price history and see upcoming deals."
        else:
            row = index.rows.get(key)
            if not row:
                continue
            name = row["name"] + " · " + index.stores[row["store"]]
            description = (
                "Check the current price, past prices and offers at other stores."
            )
        title = " ".join(name.split())[:120] + " | PriceScout"
        url += "?" + urlencode({kind: key})
        break

    image = origin + "/social.png?v=4"
    alt = "PriceScout – Search and compare prices for everyday goods across stores."
    tags = {
        "description": description,
        "og:type": "website",
        "og:locale": "en_GB",
        "og:site_name": "PriceScout",
        "og:title": title,
        "og:description": description,
        "og:url": url,
        "og:image": image,
        "og:image:type": "image/png",
        "og:image:width": "1200",
        "og:image:height": "630",
        "og:image:alt": alt,
        "twitter:card": "summary_large_image",
        "twitter:title": title,
        "twitter:description": description,
        "twitter:image": image,
        "twitter:image:alt": alt,
    }
    lines = [f'<link rel="canonical" href="{escape(url)}">']
    for key, value in tags.items():
        attr = "property" if key.startswith("og:") else "name"
        lines.append(f'<meta {attr}="{key}" content="{escape(value)}">')
    return "\n".join(lines)
