from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Lock

import httpx
import pytest

import checks
from sources import madpris

NOW = datetime.fromisoformat("2026-12-27T09:00:00+01:00").timestamp()
GTIN = "5060337502290"


@pytest.fixture(autouse=True)
def offline_rema(monkeypatch):
    monkeypatch.setattr(checks.rema, "by_barcode", lambda *args: None)


def product(code=GTIN, **overrides):
    return {
        "store": "Bilka",
        "name": "Energidrik sukkerfri",
        "brand": "Monster",
        "ean": code,
        "price_status": "observed",
        "price": 14,
        "size": "0.5 l",
        "price_last_seen_at": "2026-12-26",
        **overrides,
    }


def test_only_match_confirmed_observations():
    payload = {
        "stores": [
            product(),
            product("5741000123676", store="Føtex"),
            product(store="Netto", price_status="reverted_to_normal"),
            product(store="Meny", price_last_seen_at="2026-11-18"),
        ]
    }
    rows = checks.parse_response(payload, GTIN, "2026-12-27")
    [row] = rows
    assert row["store"] == "bilkatogo" and row["price"] == 1400
    assert row["family"] == "monster ultra white" and row["codes"] == [GTIN]
    assert row["codeSource"] == "checked"
    assert (
        checks.parse_response(
            {"stores": [product(), product(price=18)]}, GTIN, "2026-12-27"
        )
        == []
    )


def test_parallel_checks_share_one_request(tmp_path, monkeypatch):
    outbound = []
    lock = Lock()

    def get(client, resource, params, **kwargs):
        with lock:
            outbound.append((resource, params))
        return {"stores": [product()]}

    monkeypatch.setattr(madpris, "get", get)

    def lookup(j):
        return checks.lookup(
            GTIN if j % 2 else "0" + GTIN, None, cache=tmp_path, now=NOW
        )

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(lookup, range(10)))
    assert len(outbound) == 1
    assert {r["status"] for r in results} <= {"found", "pending"}
    assert sum(not r["cached"] for r in results) == 1
    assert checks.lookup(GTIN, None, cache=tmp_path, now=NOW + 3599)["cached"]
    assert len(outbound) == 1
    assert len(checks.pending_codes(tmp_path, NOW + 24 * 3600)) == 1
    assert checks.generation(tmp_path) > 0
    items = []
    checks.extend(items, {}, {}, "2026-12-27", tmp_path)
    checks.extend(items, {}, {}, "2026-12-27", tmp_path)
    assert len(items) == 1
    assert checks.additions("2027-01-03", tmp_path) == []


def test_miss_timeout_and_recovery(tmp_path, monkeypatch):
    attempts = []

    def get(*args, **kwargs):
        attempts.append(1)
        if len(attempts) == 1:
            return None
        if len(attempts) == 3:
            raise httpx.ReadTimeout("too slow")
        return {"stores": [product()]}

    monkeypatch.setattr(madpris, "get", get)

    def lookup(seconds):
        return checks.lookup(GTIN, None, cache=tmp_path, now=NOW + seconds)

    for n in range(10):
        assert lookup(n)["status"] == "no_match"
    assert len(attempts) == 1
    assert lookup(24 * 3600)["status"] == "found"
    assert lookup(25 * 3600)["status"] == "unavailable"
    assert lookup(25 * 3600 + 900)["status"] == "found"
    assert len(attempts) == 4
    with pytest.raises(ValueError):
        checks.lookup("2000000000008", None, cache=tmp_path, now=NOW)
    assert len(attempts) == 4


def test_global_budget_and_throttle(tmp_path, monkeypatch):
    monkeypatch.setattr(madpris.time, "time", lambda: NOW)

    def too_many(request):
        return httpx.Response(429, headers={"Retry-After": "1200"})

    with (
        httpx.Client(transport=httpx.MockTransport(too_many)) as client,
        pytest.raises(madpris.QuotaReached),
    ):
        madpris.get(client, "product-by-ean", {"ean": GTIN}, cache=tmp_path)
    with pytest.raises(madpris.QuotaReached):
        madpris.reserve(tmp_path, "catalog", NOW + 1199, 2)
    assert madpris.reserve(tmp_path, "catalog", NOW + 1201, 2) == 0
    assert madpris.reserve(tmp_path, "barcode", NOW + 1202, 2) == 1


def test_lookup_accepted_while_export_is_being_written(tmp_path, monkeypatch):
    import main
    from snapshot import publish

    export = tmp_path / "dk.gz"
    day = "2026-12-27"
    data = {"stores": {}, "dates": {}, "day": day, "items": [], "upcoming": []}
    monkeypatch.setattr(madpris, "get", lambda *args, **kwargs: {"stores": [product()]})
    original_additions = checks.additions
    monkeypatch.setattr(
        checks,
        "additions",
        lambda stamp, cache=None: original_additions(stamp, tmp_path),
    )
    monkeypatch.setattr(main, "file", export)
    monkeypatch.setattr(main, "today", lambda: datetime.fromtimestamp(NOW).date())
    assert checks.lookup(GTIN, None, cache=tmp_path, now=NOW)["status"] == "found"
    marker = checks.generation(tmp_path)
    publish(export, data)
    assert export.stat().st_mtime_ns >= marker
    index = main.snapshot(export.stat().st_mtime_ns, day, marker)
    assert len(index.barcode(GTIN)) == 1
    assert main.discoveries()["items"][0]["codes"] == [GTIN]
    checks.extend(data["items"], data["stores"], data["dates"], day, tmp_path)
    publish(export, data)
    after = main.snapshot(export.stat().st_mtime_ns, day, marker)
    assert len(after.barcode(GTIN)) == 1
    main.snapshot.cache_clear()
