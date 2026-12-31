import httpx
import pytest

import checks
import previous
from sources import madpris, rema

CODE = "5712877247260"
DAY = "2026-12-29"


def test_archive_is_historical_filtered_and_keeps_latest(tmp_path):
    row = {
        "name": "Blossa Gløgg",
        "store": "fotex",
        "sourceDay": "2026-12-23",
        "price": 5900,
        "codes": [CODE],
    }
    previous.remember(
        tmp_path,
        [
            row,
            dict(row, price=5500, sourceDay="2026-11-20"),
            dict(row, store="netto", codes=["2000000000008"]),
            dict(row, store="bilka", flyer=True),
        ],
    )
    for query in ["blossa glögg", "Blossa Gløgg", "blossa gloegg"]:
        assert previous.search(tmp_path, query, DAY, ["fotex", "netto", "bilka"]) == [
            {
                "name": row["name"],
                "price": 5900,
                "day": row["sourceDay"],
                "code": CODE,
                "store": "fotex",
            }
        ]
    assert not previous.search(tmp_path, "blossa", row["sourceDay"], ["fotex"])
    assert not previous.search(tmp_path, "blossa", DAY, ["netto"])


def listing():
    return {
        "id": 123,
        "name": "GLØGG",
        "underline": "75 CL / BLOSSA",
        "barcodes": [CODE],
        "images": [],
        "department": {"slug": "drinks"},
        "category": {"name": "Vin"},
        "is_available_in_all_stores": False,
        "prices": [
            {
                "starting_at": "2026-12-28",
                "ending_at": "2026-12-30",
                "price": 50,
                "is_campaign": True,
                "deposit": None,
                "max_quantity": 3,
                "price_over_max_quantity": 60,
                "compare_unit": "ltr",
                "compare_unit_price": 66.67,
            }
        ],
    }


@pytest.mark.parametrize("kind", ["wrong", "exact", "ambiguous", "expired", "weight"])
def test_direct_lookup(tmp_path, kind):
    item = listing()
    if kind == "wrong":
        item["barcodes"] = ["5712877247246"]
    if kind == "expired":
        item["prices"][0]["ending_at"] = "2026-12-28"
    if kind == "weight":
        item["is_weight_item"] = True

    def reply(request):
        assert request.url.params["query"] == CODE
        return httpx.Response(
            200, json={"data": [item] * (2 if kind == "ambiguous" else 1)}
        )

    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        row = rema.by_barcode(client, CODE, DAY, tmp_path)
    if kind != "exact":
        assert row is None
    else:
        assert row["price"] == 5000 and row["limit"] == 3 and row["over"] == 6000
        assert row["limited"] and row["codes"] == [CODE]


def test_direct_works_during_aggregator_failure(tmp_path, monkeypatch):
    def offline(*args, **kwargs):
        raise madpris.QuotaReached()

    monkeypatch.setattr(madpris, "get", offline)

    def reply(request):
        return httpx.Response(200, json={"data": [listing()]})

    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        result = checks.lookup(CODE, client, cache=tmp_path, now=1798545600)
    assert result["status"] == "found" and result["items"][0]["source"] == "rema1000"


def test_refresh_replaces_only_stale_seller_and_keeps_history(monkeypatch):
    fresh = rema.rema_listing(listing(), DAY, {})
    old = dict(
        fresh, id="original", sourceDay="2026-12-10", price=6500, h=[["20261210", 6500]]
    )
    monkeypatch.setattr(checks, "additions", lambda *args: [fresh])
    items = [old]
    checks.extend(items, {}, {}, DAY)
    assert old["price"] == 6500 and old["h"] == [["20261210", 6500]]
    assert (
        len(items) == 1 and items[0]["id"] == "original" and items[0]["price"] == 5000
    )
    assert items[0]["h"] == [["20261229", 5000], ["20261210", 6500]]
    items[0]["price"] = 4100
    checks.extend(items, {}, {}, DAY)
    assert items[0]["price"] == 4100
