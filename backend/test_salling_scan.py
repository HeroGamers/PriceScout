import json
from datetime import datetime

import httpx
import pytest

import checks
from market import Market
from sources import madpris, salling_scan

DAY = "2026-12-31"
NOW = datetime.fromisoformat(DAY + "T13:00:00+01:00").timestamp()
GTIN = "5701234567899"
ITEM = {
    "ean": GTIN,
    "description": "Brand",
    "name": "Test",
    "price": 6.89,
    "contents": 0.33,
    "contentsUnit": "l",
    "unitPrice": 20.88,
    "deposit": {"text": "PANT"},
}


def test_only_verified_branch_prices():
    payload = {"instore": ITEM, "online": {"price": 1}, "member": {"price": 3}}
    row = salling_scan.parse(payload, "0" + GTIN, "salling-5253", DAY)
    assert row["price"] == 689 and row["qty"] == 330 and row["unit"] == "ml"
    assert row["depositRequired"] and row["deposit"] is None
    assert (
        row["store"] == "bilka"
        and row["name"] == "Brand Test"
        and row["branchId"] == "5253"
    )
    assert row["codes"] == [GTIN] and row["sourceDay"] == DAY
    assert (
        salling_scan.parse(
            {"instore": {**ITEM, "name": ""}}, GTIN, "salling-7339", DAY
        )["name"]
        == "Brand"
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"ean": "5741000119020"},
        {"ean": None},
        {"storeId": "7339"},
        {"memberOnly": True},
        {"maxQuantity": 3},
        {"isWeightItem": True},
        {"price": 0},
        {"price": True},
        {"price": None},
        {"price": -1},
        {"price": 2.123},
        {"price": float("inf")},
        {"name": "", "description": ""},
        {"name": None, "description": None, "contents": None, "contentsUnit": None},
    ],
)
def test_rejects_mismatches_and_conditioned_or_invalid_prices(changes):
    assert not salling_scan.parse(
        {"instore": {**ITEM, **changes}}, GTIN, "salling-5253", DAY
    )


def test_scanner_keeps_salling_cached_separately_and_out_of_national_catalogue(
    tmp_path, monkeypatch
):
    attempted = []
    monkeypatch.setattr(madpris, "get", lambda *a, **kw: None)
    monkeypatch.setattr(madpris, "reserve", lambda *a: 0)

    def handle(req):
        assert str(req.url).split("?")[0] == salling_scan.PRODUCT
        assert set(req.url.params) == {"articleId", "storeId"}
        assert not {"authorization", "x-api-key", "cookie"} & set(req.headers)
        assert req.url.params["articleId"] == GTIN
        attempted.append(req.url.params["storeId"])
        price = 7.25 if req.url.params["storeId"] == "2230" else ITEM["price"]
        return httpx.Response(200, json={"instore": {**ITEM, "price": price}})

    index = Market(
        {
            "stores": {
                "bilka": "Bilka",
                "netto": "Netto",
                "bilkatogo": "BilkaToGo",
                "fotex": "Føtex",
            },
            "day": DAY,
            "dates": {"bilkatogo": DAY},
            "items": [
                {
                    "id": "test",
                    "store": "bilkatogo",
                    "price": 299,
                    "codes": [GTIN],
                    "name": "Brand Test",
                    "qty": 330,
                    "unit": "ml",
                }
            ],
        }
    )
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        for i in range(2):
            result = checks.missing(
                index, GTIN, ["bilka", "bilkatogo"], client, cache=tmp_path, now=NOW + i
            )
            assert result["coverage"] == {"bilkatogo": "indexed", "bilka": "found"}
            assert not result["items"] and result["cached"] == bool(i)
            assert result["branches"][0]["price"] == 689
            assert not result["scheduled"]
        assert attempted == ["5253"]
        result = checks.missing(
            index, GTIN, ["netto"], client, cache=tmp_path, now=NOW + 3
        )
        assert attempted == ["5253", "7339"]
        assert result["branches"][0]["store"] == "netto" and not result["scheduled"]
        for i in range(2):
            result = checks.missing(
                index,
                GTIN,
                ["fotex", "bilka", "netto"],
                client,
                cache=tmp_path,
                now=NOW + 4 + i,
            )
            assert attempted == ["5253", "7339", "2230"]
            assert result["cached"] == bool(i)
            assert not result["items"] and not result["scheduled"]
            by_store = {r["store"]: r for r in result["branches"]}
            assert set(by_store) == {"fotex", "bilka", "netto"}
            assert by_store["bilka"]["price"] == by_store["netto"]["price"] == 689
            fotex = by_store["fotex"]
            assert fotex["branch"] == "Føtex · 2230" and fotex["price"] == 725
            assert fotex["depositRequired"] and fotex["deposit"] is None
        assert not checks.additions(DAY, tmp_path)
        assert not checks.pending_codes(tmp_path, NOW + 86400)
        assert not checks.generation(tmp_path)
        assert "internalArticleId" not in json.dumps(result)


def test_queued_branch_respects_a_new_pause(tmp_path, monkeypatch):
    clock = [NOW]
    quota = tmp_path / "salling"
    monkeypatch.setattr(madpris.time, "time", lambda: clock[0])
    assert madpris.reserve(quota, "barcode", NOW, 1) == 0

    def during_wait(delay):
        assert delay == 1
        madpris.pause(quota, httpx.Response(503, headers={"Retry-After": "75"}))
        clock[0] += delay

    monkeypatch.setattr(madpris.time, "sleep", during_wait)
    with pytest.raises(madpris.QuotaReached, match="backoff"):
        salling_scan.by_barcode(None, GTIN, DAY, tmp_path, "salling-7339")
    assert madpris.reserve(quota, "barcode", NOW + 76, 1) == 0


def test_branch_quota_and_retry(tmp_path):
    def handle(req):
        return httpx.Response(429, headers={"Retry-After": "1200"})

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        with pytest.raises(madpris.QuotaReached):
            salling_scan.by_barcode(client, GTIN, DAY, tmp_path, "salling-5253")
        with pytest.raises(madpris.QuotaReached, match="backoff"):
            salling_scan.by_barcode(client, GTIN, DAY, tmp_path, "salling-7339")
