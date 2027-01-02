import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Event, Lock

import httpx
import pytest

import checks
from sources import madpris

NOW = datetime.fromisoformat("2026-12-27T09:00:00+01:00").timestamp()
GTIN = "5060337502290"


@pytest.fixture(autouse=True)
def offline_rema(monkeypatch):
    monkeypatch.setattr(checks.rema, "by_barcode", lambda *args: None)
    monkeypatch.setattr(checks.salling_scan, "by_barcode", lambda *args: None)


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
    main.published.cache_clear()


def test_scan_reuses_published_index_and_keeps_inflight_readers_intact(monkeypatch):
    import main
    import query

    day = "2026-12-27"
    first, second = checks.parse_response(
        {"stores": [product(), product(store="Netto")]}, GTIN, day
    )
    base = dict(first, price=800)
    data = {
        "day": day,
        "items": [base],
        "stores": {base["store"]: "BilkaToGo"},
        "dates": {base["store"]: day},
    }
    catalogue = main.PublishedCatalogue(data, day)
    original = catalogue.market(0)
    results = [first]
    monkeypatch.setattr(checks, "additions", lambda *args: results)
    assert catalogue.market(1) is original
    assert original.barcode(GTIN) == [base]
    assert original.rows[base["id"]]["price"] == 800

    calls = []
    key = query.key

    def counted(row, **kwargs):
        calls.append(row["id"])
        return key(row, **kwargs)

    monkeypatch.setattr(query, "key", counted)
    results.append(second)
    new = catalogue.market(2)
    assert set(calls) == {second["id"]}
    assert new.barcode(GTIN) == [base, second]
    assert original.barcode(GTIN) == [base] and "netto" not in original.stores
    assert catalogue.market(3) is new
    results.clear()
    assert catalogue.market(4).barcode(GTIN) == [base]
    assert new.barcode(GTIN) == [base, second]


def test_scan_correction_reuses_id_but_replaces_search_terms_and_history(monkeypatch):
    import main

    day = "2026-12-27"
    [found] = checks.parse_response({"stores": [product()]}, GTIN, day)
    old = dict(
        found,
        name="Old name",
        sourceDay="2026-12-21",
        h=[["20261210", 900]],
        price=900,
    )
    old.pop("family", None)
    data = {
        "day": day,
        "items": [old],
        "stores": {old["store"]: "BilkaToGo"},
        "dates": {old["store"]: old["sourceDay"]},
    }
    catalogue = main.PublishedCatalogue(data, day)
    initial = catalogue.market(0)
    monkeypatch.setattr(checks, "additions", lambda *args: [found])
    updated = catalogue.market(1)
    assert initial.search_keys[old["id"]] != updated.search_keys[old["id"]]
    assert initial.rows[old["id"]]["price"] == 900
    assert updated.rows[old["id"]]["price"] == 1400
    assert updated.rows[old["id"]]["h"] == found["h"] + old["h"]
    assert catalogue.market(2) is updated
    assert catalogue.market(0).barcode(GTIN) == [old]


def test_recheck_restores_only_the_matching_hidden_price(monkeypatch):
    import main

    day = "2026-12-27"
    [found] = checks.parse_response({"stores": [product()]}, GTIN, day)
    old = dict(found, id="original", sourceDay="2026-12-15", h=[["20261215", 1400]])
    other = dict(old, id="other", codes=["5741000123676"])
    del other["sourceDay"]
    data = {
        "day": day,
        "items": [old, other],
        "stores": {"bilkatogo": "BilkaToGo"},
        "dates": {"bilkatogo": "2026-12-15"},
    }
    catalogue = main.PublishedCatalogue(data, day)
    initial = catalogue.market(0)
    assert not initial.current
    monkeypatch.setattr(checks, "additions", lambda *args: [found])
    updated = catalogue.market(1)
    assert list(updated.rows) == ["original"]
    assert updated.rows["original"]["h"] == found["h"] + old["h"]
    assert updated.dates["bilkatogo"] == found["sourceDay"]
    assert updated.expired["other"]["last_seen"] == "2026-12-15"
    assert not initial.current and "sourceDay" not in other
    assert not catalogue.market(0).current


def test_one_silent_provider_does_not_stop_independent_rechecks(tmp_path, monkeypatch):
    second = "5741000123676"
    requested = []

    def observe(source, code, client, day, cache):
        requested.append((source, code))
        if source == "madpris" and day != "2026-12-27":
            raise httpx.ReadTimeout("too slow")
        return [
            {
                "sourceDay": day,
                "price": 1400,
                "store": "rema1000",
                "codes": [code],
                "source": source,
            }
        ], True

    monkeypatch.setattr(checks, "fetch_source", observe)
    for offset, code in enumerate([GTIN, second]):
        checks.lookup(code, None, cache=tmp_path, now=NOW + offset, sources={"madpris"})
    checks.lookup(second, None, cache=tmp_path, now=NOW + 2, sources={"rema1000"})
    requested.clear()
    monkeypatch.setattr(checks.time, "time", lambda: NOW + 86400)
    checks.refresh(None, tmp_path)
    assert requested == [("madpris", GTIN), ("rema1000", second)]
    stamps = {
        r["codes"][0]: r["sourceDay"] for r in checks.additions("2026-12-28", tmp_path)
    }
    assert stamps == {GTIN: "2026-12-27", second: "2026-12-28"}
    [still_fresh] = checks.additions("2026-12-31", tmp_path)
    assert still_fresh["codes"] == [second]
    assert not checks.additions("2027-01-01", tmp_path)


def test_incremental_discoveries_match_full_index_in_every_bucket(monkeypatch):
    import main
    from market import Market

    day = "2026-12-27"
    rows = checks.parse_response(
        {"stores": [product(store=s) for s in ("Bilka", "Netto", "Spar")]}, GTIN, day
    )
    for row in rows:
        row.update(
            productKey="same-product",
            possibleCodes=["5741000123676"],
            kind="energy",
            family="same-family",
            h=[["20261226", 1400], ["20261225", 1500]],
        )
    base = rows[0]
    data = {
        "day": day,
        "items": [base],
        "stores": {base["store"]: "BilkaToGo"},
        "dates": {base["store"]: day},
        "upcoming": [dict(base, id="later", starts="2026-12-30", upcoming=True)],
    }
    catalogue = main.PublishedCatalogue(data, day)
    held = []
    for revision in range(3):
        monkeypatch.setattr(checks, "additions", lambda *_, n=revision + 1: rows[:n])
        delta = catalogue.market(revision)
        expected = {
            **data,
            "items": data["items"].copy(),
            "stores": data["stores"].copy(),
            "dates": data["dates"].copy(),
        }
        checks.extend(expected["items"], expected["stores"], expected["dates"], day)
        held.append((delta, Market(expected, day)))
    for delta, complete in held:
        assert vars(delta) == vars(complete)


def test_sold_out_price_cannot_return_through_scan_or_cached_discovery(
    monkeypatch, tmp_path
):
    import main
    import snapshot

    day = "2026-12-27"
    offer = product(url="https://www.bilkatogo.dk/produkt/energy/123/")
    monkeypatch.setattr(madpris, "get", lambda *a, **k: {"stores": [offer]})
    data = {
        "day": day,
        "items": [],
        "stores": {"bilkatogo": "BilkaToGo"},
        "dates": {"bilkatogo": day},
        "soldOut": {"bilkatogo-123": day},
    }
    catalogue = main.PublishedCatalogue(data, day)
    result = checks.missing(
        catalogue.market(0), GTIN, {"bilkatogo"}, None, cache=tmp_path, now=NOW
    )
    assert result["coverage"] == {"bilkatogo": "sold_out"}
    assert (
        result["status"] == "sold_out"
        and not result["items"]
        and not result["scheduled"]
    )
    (row,) = checks.additions(day, tmp_path)
    assert checks.sold_out_at_shop(row, data["soldOut"])
    assert not checks.sold_out_at_shop(
        dict(row, sourceDay="2026-12-28"), data["soldOut"]
    )
    assert not checks.sold_out_at_shop(dict(row, store="bilka"), data["soldOut"])
    assert checks.sold_out_at_shop(dict(row, link=None), {row["id"]: day})
    assert not checks.sold_out_at_shop(row, {row["id"]: day, "bilkatogo-456": day})
    monkeypatch.setattr(checks, "additions", lambda *_: [row])
    index = catalogue.market(1)
    assert not index.barcode(GTIN)
    monkeypatch.setattr(main, "file", tmp_path / "dk.gz")
    snapshot.publish(main.file, data)
    assert main.discoveries() == {"items": [], "stores": {}}
    snapshot.publish(main.file, {**data, "soldOut": {}})
    assert main.discoveries()["items"] == [row]
    monkeypatch.setattr(main, "current", lambda: index)
    old = {"id": "bilkatogo-123", "codes": [GTIN], "store": "bilkatogo"}
    monkeypatch.setattr(main.references, "retired", lambda *_: old)
    assert main.last_seen(old["id"]) == {
        "status": "retired",
        "listing": old,
        "sold_out_on": day,
        "barcode_candidates": [],
    }


def test_scanner_checks_only_uncovered_selected_sellers(monkeypatch, tmp_path):
    from market import Market

    day = "2026-12-27"
    index = Market(
        {
            "stores": {
                "rema1000": "REMA 1000",
                "fotex": "Føtex",
                "netto": "Netto",
                "bilkatogo": "BilkaToGo",
            },
            "day": day,
            "dates": {"rema1000": day, "fotex": day, "netto": "2026-12-18"},
            "items": [
                {
                    "id": name,
                    "store": name,
                    "codes": [GTIN],
                    "price": 1100,
                    "name": "Water",
                    "unit": "ml",
                    "qty": 500,
                }
                for name in ("rema1000", "fotex", "netto")
            ],
        }
    )
    calls = []

    def find(*args, **kwargs):
        calls.append("madpris")
        return {"stores": [product(store="Netto"), product()]}

    monkeypatch.setattr(madpris, "get", find)
    monkeypatch.setattr(checks.rema, "by_barcode", lambda *a: calls.append("rema1000"))
    for _ in range(10):
        result = checks.missing(
            index, GTIN, ["rema1000", "fotex"], None, cache=tmp_path, now=NOW
        )
        assert result["status"] == "indexed"
    assert not calls
    result = checks.missing(
        index,
        GTIN,
        ["rema1000", "fotex", "netto", "other"],
        None,
        cache=tmp_path,
        now=NOW,
    )
    assert calls == ["madpris"]
    assert "salling-2230" not in result["sources"]
    assert result["coverage"] == {
        "rema1000": "indexed",
        "fotex": "indexed",
        "netto": "found",
        "other": "unsupported",
    }
    assert [r["store"] for r in result["items"]] == ["netto"]
    result = checks.missing(index, GTIN, ["bilkatogo"], None, cache=tmp_path, now=NOW)
    assert result["cached"] and calls == ["madpris"]
    assert result["coverage"] == {"bilkatogo": "found"}


@pytest.mark.parametrize(
    "flag",
    ["groupOffer", "sizeConflict", "member", "variableWeight", "variantConflict"],
)
def test_ineligible_pack_cannot_hide_a_verified_scan(flag, monkeypatch, tmp_path):
    from market import Market

    day = "2026-12-27"
    index = Market(
        {
            "stores": {"bilkatogo": "BilkaToGo"},
            "day": day,
            "dates": {"bilkatogo": day},
            "items": [
                {
                    "id": "ambiguous",
                    "store": "bilkatogo",
                    "codes": [GTIN],
                    "price": 1600,
                    "name": "Energidrik",
                    "unit": "ml",
                    "qty": 500,
                    flag: True,
                }
            ],
        }
    )
    monkeypatch.setattr(madpris, "get", lambda *a, **kw: {"stores": [product()]})
    result = checks.missing(index, GTIN, ["bilkatogo"], None, cache=tmp_path, now=NOW)
    assert result["coverage"] == {"bilkatogo": "found"}
    assert [r["price"] for r in result["items"]] == [1400]


def test_per_source_lease_retries_only_the_failed_source(tmp_path, monkeypatch):
    calls = []

    def find(*args, **kwargs):
        calls.append("madpris")
        return {"stores": [product()]}

    def direct(*args):
        calls.append("rema")
        raise httpx.ReadTimeout("too slow")

    monkeypatch.setattr(madpris, "get", find)
    monkeypatch.setattr(checks.rema, "by_barcode", direct)
    result = checks.lookup(GTIN, None, cache=tmp_path, now=NOW)
    assert result["status"] == "found"
    assert result["sources"]["rema1000"]["status"] == "unavailable"
    assert result["sources"]["madpris"]["status"] == "found"
    checks.lookup(GTIN, None, cache=tmp_path, now=NOW + 901)
    assert calls.count("rema") == 2 and calls.count("madpris") == 1
    assert len(checks.additions("2026-12-27", tmp_path)) == 1


def test_http_date_backoff_never_shortens_an_existing_pause(tmp_path, monkeypatch):
    from email.utils import formatdate

    monkeypatch.setattr(madpris.time, "time", lambda: NOW)
    madpris.reserve(tmp_path, "barcode", NOW, 1)
    madpris.pause(
        tmp_path,
        httpx.Response(
            429, headers={"Retry-After": formatdate(NOW + 7200, usegmt=True)}
        ),
    )
    madpris.pause(tmp_path, httpx.Response(429, headers={"Retry-After": "60"}))
    with pytest.raises(madpris.QuotaReached):
        madpris.reserve(tmp_path, "barcode", NOW + 7000, 1)


def test_code_only_check_does_not_treat_stale_prices_as_verified(monkeypatch):
    from fastapi.testclient import TestClient

    import main
    from market import Market

    day = "2026-12-27"
    [found] = checks.parse_response({"stores": [product()]}, GTIN, day)
    rows = [dict(found, id="old", sourceDay="2026-12-23")]
    data = {
        "day": day,
        "items": rows,
        "stores": checks.stores(),
        "dates": {"bilkatogo": day},
    }
    monkeypatch.setattr(main, "current", lambda: Market(data))
    calls = []

    def recheck(index, code, stores, client):
        calls.append(code)
        return {"status": "unavailable", "items": []}

    monkeypatch.setattr(checks, "missing", recheck)
    client = TestClient(main.app)
    assert client.get("/api/v1/search", params={"q": GTIN}).json()["items"][0]["stale"]
    assert calls == []
    assert (
        client.post("/api/v1/checks", json={"code": GTIN}).json()["status"]
        == "unavailable"
    )
    rows.append(found)
    result = client.post("/api/v1/checks", json={"code": GTIN}).json()
    assert result["status"] == "indexed" and len(result["items"]) == 1
    assert not result["items"][0]["stale"] and calls == [GTIN]


def test_checks_api_handles_missing_selected_stores_without_contacting_others(
    tmp_path, monkeypatch
):
    from fastapi.testclient import TestClient

    import main
    from market import Market

    day = "2026-12-27"
    index = Market(
        {
            "stores": {"rema1000": "REMA 1000"},
            "dates": {"rema1000": day},
            "day": day,
            "items": [
                {
                    "id": "test",
                    "store": "rema1000",
                    "name": "Test",
                    "codes": [GTIN],
                    "price": 1100,
                    "qty": 500,
                    "unit": "ml",
                    "h": [["20261227", 1100]],
                }
            ],
        }
    )
    monkeypatch.setattr(main, "current", lambda: index)
    original = checks.missing
    monkeypatch.setattr(
        checks, "missing", lambda *a: original(*a, cache=tmp_path, now=NOW)
    )
    requested = []

    def scanner(client, code, day, cache, source):
        requested.append(source)
        return checks.salling_scan.parse(
            {"instore": {"ean": code, "name": "Demo", "price": 3}}, code, source, day
        )

    monkeypatch.setattr(checks.salling_scan, "by_barcode", scanner)

    def no_other(*args, **kwargs):
        pytest.fail("Unexpected external request")

    monkeypatch.setattr(madpris, "get", no_other)
    monkeypatch.setattr(checks.rema, "by_barcode", no_other)
    client = TestClient(main.app)
    sources = client.get("/api/v1/checks/sources").json()
    assert sources["stores"]["bilka"] == "Bilka"
    assert sources["sources"]["salling-2230"] == ["fotex"]
    assert sources["branches"]["salling-2230"]["branchId"] == "2230"
    url = "/api/v1/checks"
    assert client.post(url, json={"code": GTIN}).json()["status"] == "indexed"
    assert client.post(url, json={"code": GTIN, "stores": []}).status_code == 422
    assert (
        client.post(
            url, json={"code": GTIN, "stores": ["bilka"], "storeId": 7339}
        ).status_code
        == 422
    )
    assert (
        client.post(
            url,
            json={"code": GTIN, "stores": ["bilka"]},
            headers={"Origin": "https://other.invalid"},
        ).status_code
        == 403
    )
    result = client.post(url, json={"code": GTIN, "stores": ["bilka", "rema1000"]})
    assert result.status_code == 200 and result.json()["coverage"] == {
        "bilka": "found",
        "rema1000": "indexed",
    }
    assert not result.json()["items"] and result.json()["branches"][0]["price"] == 300
    assert requested == ["salling-5253"]

    original_updates = checks.missing_updates
    monkeypatch.setattr(
        checks,
        "missing_updates",
        lambda *a: original_updates(*a, cache=tmp_path, now=NOW),
    )
    progress = client.post(
        url,
        json={"code": GTIN, "stores": ["bilka", "rema1000"]},
        headers={"Accept": "application/x-ndjson"},
    )
    assert progress.status_code == 200
    assert progress.headers["content-type"] == "application/x-ndjson"
    assert progress.headers["cache-control"] == "no-store"
    updates = [json.loads(line) for line in progress.iter_lines()]
    assert len(updates) == 1
    assert updates[0]["coverage"] == result.json()["coverage"]
    assert updates[0]["cached"]
    assert requested == ["salling-5253"]


def test_scanner_streams_each_branch_without_waiting_for_other_providers(
    monkeypatch, tmp_path
):
    slow = Event()

    def scanner(client, code, day, cache, source):
        if source == "salling-7339":
            assert slow.wait(5)
        return checks.salling_scan.parse(
            {"instore": {"ean": code, "name": "Danskvand", "price": 6.89}},
            code,
            source,
            day,
        )

    monkeypatch.setattr(checks.salling_scan, "by_barcode", scanner)
    stream = checks.lookup_updates(
        GTIN,
        None,
        cache=tmp_path,
        now=NOW,
        wanted={"netto", "bilka"},
        sources={"salling-7339", "salling-5253"},
    )
    try:
        first = next(stream)
        assert first["partial"]
        assert first["coverage"] == {"bilka": "found", "netto": "pending"}
        assert [r["branchId"] for r in first["branches"]] == ["5253"]
    finally:
        slow.set()
    (last,) = stream
    assert "partial" not in last and last["status"] == "found"
    assert {r["branchId"] for r in last["branches"]} == {"5253", "7339"}
    assert not last["items"] and not checks.additions("2026-12-27", tmp_path)


def test_fotex_can_stream_first_on_a_cold_scan(monkeypatch, tmp_path):
    release = Event()

    def fetch(source, code, client, day, cache):
        if source != "salling-2230":
            assert release.wait(5)
            return [], False
        row = checks.salling_scan.parse(
            {"instore": {"ean": code, "name": "Danskvand", "price": 7.25}},
            code,
            source,
            day,
        )
        return [row], True

    monkeypatch.setattr(checks, "fetch_source", fetch)
    stream = checks.lookup_updates(GTIN, None, cache=tmp_path, now=NOW)
    try:
        first = next(stream)
        assert first["partial"]
        assert first["sources"]["salling-2230"]["status"] == "found"
        assert first["branches"][0]["store"] == "fotex"
    finally:
        release.set()
    last = list(stream)[-1]
    assert last["coverage"]["fotex"] == "found"
    assert last["branches"] == first["branches"] and not last["items"]
