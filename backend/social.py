"""Crawler-readable previews for public links, independent of browser state."""

import re
from html import escape
from urllib.parse import urlencode


def metadata(origin, params, public_market):
    title = "PriceScout · Sammenlign dagligvarer"
    description = (
        "Sammenlign priser på dagligvarer i danske butikker. "
        "Se prishistorik, kommende tilbud og hvor din indkøbskurv er billigst."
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
            description = (
                "Sammenlign priser på tværs af butikker, og se prishistorik og tilbud."
            )
        else:
            row = index.rows.get(key)
            if not row:
                continue
            name = row["name"] + " · " + index.stores[row["store"]]
            description = (
                "Se pris, prishistorik og tilbud, og sammenlign med andre butikker."
            )
        title = " ".join(name.split())[:120] + " | PriceScout"
        url += "?" + urlencode({kind: key})
        break

    image = origin + "/social.png"
    alt = "PriceScout – Sammenlign dagligvarepriser på tværs af danske butikker"
    tags = {
        "description": description,
        "og:type": "website",
        "og:locale": "da_DK",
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
