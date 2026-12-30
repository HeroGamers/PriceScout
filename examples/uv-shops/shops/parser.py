"""Synthetic YAML feed using a dependency from this checkout."""

import yaml
from pricescout_collectors import Offer


def parse(store, text, day):
    for item in yaml.safe_load(text):
        yield Offer(
            id=f"{store}-{item['sku']}",
            store=store,
            name=item["name"],
            price=item["ore"],
            observed=day,
            link="https://example.org/tea",
            domain="groceries",
        )
