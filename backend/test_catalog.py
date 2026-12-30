from datetime import date

from pricescout_collectors.dk import coop

import catalog


def test_refresh_overlaps_hosts_and_serializes_nemlig(tmp_path, monkeypatch):
    import json
    from threading import Barrier, get_ident

    import httpx

    monkeypatch.setattr(catalog, "DATA", tmp_path)
    monkeypatch.setattr(catalog, "STORES", {})
    (tmp_path / "nemlig-archive.json").write_text("{}")
    for source, attr in [
        (catalog.pantry, "DEPARTMENTS"),
        (catalog.drinks, "PAGES"),
        (catalog.members, "URLS"),
    ]:
        monkeypatch.setattr(source, attr, {})

    def offline(*args, **kwargs):
        raise httpx.ConnectError("offline test")

    monkeypatch.setattr(httpx.Client, "get", offline)
    for mod, name in [
        (catalog.weekly, "collect"),
        (catalog.leaflets, "collect"),
        (catalog.checks, "refresh"),
        (catalog.madpris, "collect"),
        (catalog.webshops, "collect_helsam"),
        (catalog.webshops, "collect_motatos"),
        (catalog.grocers, "collect_aar"),
        (catalog.grocers, "collect_organic"),
        (catalog.retail, "collect_bevco"),
        (catalog.retail, "collect_jware"),
        (catalog.retail, "collect_sartorvet"),
        (catalog.open_prices, "collect"),
    ]:
        monkeypatch.setattr(mod, name, lambda client: None)

    # These use additional arguments and may launch a browser or touch live caches.
    for source in (
        catalog.bilkatogo,
        catalog.flyer_history,
        catalog.branches,
        catalog.print_flyers,
        catalog.salling_flyers,
    ):
        monkeypatch.setattr(source, "collect", lambda *args: None)

    barrier = Barrier(4, timeout=5)
    clients = {}
    chain = []

    def reader(name):
        def first(session):
            clients[name] = session
            barrier.wait()
            status = json.loads((tmp_path / "collection.json").read_bytes())
            assert status["status"] == "started" and len(status["running"]) == 4
            barrier.wait()
            if name == "wolt":
                raise ValueError("unavailable")
            if name == "nemlig":
                chain.append(("root", session, get_ident()))

        return first

    monkeypatch.setattr(catalog.extra, "collect_lidl", reader("main"))
    monkeypatch.setattr(catalog.wolt, "collect", reader("wolt"))
    monkeypatch.setattr(catalog.spar, "collect", reader("spar"))
    monkeypatch.setattr(catalog.extra, "collect_nemlig", reader("nemlig"))
    monkeypatch.setattr(
        catalog.nemlig,
        "collect_shelves",
        lambda c: chain.append(("shelves", c, get_ident())),
    )
    monkeypatch.setattr(catalog.extra, "online", lambda day: [])
    monkeypatch.setattr(
        catalog.nemlig_codes,
        "collect",
        lambda c, rows, day: chain.append(("labels", c, get_ident())),
    )
    catalog.download({})
    assert len(set(clients.values())) == 4
    assert all(c.is_closed for c in clients.values())
    assert [item[0] for item in chain] == ["root", "shelves", "labels"]
    assert {item[1] for item in chain} == {clients["nemlig"]}
    assert len({item[2] for item in chain}) == 1
    status = json.loads((tmp_path / "collection.json").read_bytes())
    assert status["status"] == "complete" and not status["running"]
    assert status["attempts"]["sources.wolt.collect"] == "ValueError"
    assert status["attempts"]["nemlig-codes"] == "ok"
    assert status["attempts"]["sources.spar.collect"] == "ok"


def test_quantity():
    assert catalog.measure("8 x 0,50 l") == (4000, "ml")
    assert catalog.measure("350 GR.") == (350, "g")
    assert catalog.measure("575 g", 580, "g") == (580, "g")
    assert catalog.measure("2 liter", 500, "ml") == (0, "")


def test_historical():
    fixture = {
        "data": [
            0,
            "a",
            "Tea",
            "",
            1,
            1,
            0,
            9,
            10,
            "g",
            "g",
            10,
            0,
            0,
            "",
            0,
            "b",
            "Milk",
            "",
            0,
            1,
            0,
            12,
            1,
            "l",
            "l",
            1,
            0,
            0,
            "",
        ],
        "n": 2,
        "dates": ["20261225"],
    }
    assert list(catalog.entries(fixture)) == [("b", "Milk", [("20261225", 12, 1, "l")])]


def test_coop():
    html = '<div class="offer-wrapper"><div class="offer"><a class="image-wrapper" href="/avis/?view_id=1234"></a><p class="price">39 <span class="superscript">95</span></p><p class="header"><b>Pepsi Max</b></p><p class="info-text">Maks. 6 pakker</p></div></div>'
    result = [
        catalog.catalogue_offer(o)
        for o in coop.parse("brugsen", html * 2, date(2026, 12, 27))
    ]
    assert len(result) == 1
    assert result[0]["price"] == 3995
    assert result[0]["limit"] == 6


def test_flyer_dates():
    import extra

    doc = {
        "chain": "365discount",
        "updated": "2026-12-26T05:30:00Z",
        "fields": ["navn", "beskrivelse", "pris", "fra", "til", "tilbudId"],
        "items": [["Kaffe", "Max. 2 stk.", 29.95, "2026-12-25", "2026-12-27", "12"]],
    }
    assert not list(extra.flyers([doc], "2026-12-24"))
    assert not list(extra.flyers([doc], "2026-12-28"))
    (row,) = extra.flyers([doc, doc], "2026-12-27")
    assert row["price"] == 2995
    assert row["limit"] == 2


def test_compact_json_can_be_read_one_block_at_a_time(tmp_path):
    import gzip
    import json

    import snapshot

    path = tmp_path / "dk.mobile.gz"
    items = [
        {"id": str(i), "name": 'Æble\n"øko", æg', "h": [["20261225", 650]]}
        for i in range(5)
    ]
    data = {"day": "2026-12-27", "items": items, "upcoming": [items[-1]]}
    snapshot.write_mobile(path, data, block_size=2)
    raw = gzip.decompress(path.read_bytes())
    header, *blocks, end = raw.split(b"\n")
    assert end == b"]}"
    assert json.loads(header + end)["itemCount"] == 5
    assert [len(json.loads(b"[" + b.removesuffix(b",") + b"]")) for b in blocks] == [
        2,
        2,
        1,
    ]
    whole = json.loads(raw)
    assert whole["items"] == [snapshot.compact(i) for i in items]
    assert whole["upcoming"] == [snapshot.compact(items[-1])]
    assert all(snapshot.changes(i) == [["20261225", 650]] for i in whole["items"])


def test_catalogue_enabled_domains(monkeypatch):
    import pytest

    monkeypatch.setenv("PRICESCOUT_COLLECTOR_DOMAINS", " Groceries ")
    selected = catalog.collector_selection()
    assert selected.domains == ("groceries",)
    assert selected.sources(catalog.COLLECTORS.values())
    for bad in ("", "groceries,typo"):
        monkeypatch.setenv("PRICESCOUT_COLLECTOR_DOMAINS", bad)
        with pytest.raises(ValueError):
            catalog.collector_selection()


def test_external_cached_catalogue(tmp_path, monkeypatch):
    from datetime import datetime
    from pathlib import Path
    from zoneinfo import ZoneInfo

    import pytest
    from pricescout_collectors.plugins import cache_for

    examples = Path(__file__).parent / "packages/collectors/examples"
    monkeypatch.setenv("PRICESCOUT_COLLECTOR_PATHS", str(examples / "local_shop.py"))
    monkeypatch.setenv("PRICESCOUT_COLLECTOR_DOMAINS", "groceries")
    monkeypatch.setattr(catalog, "DATA", tmp_path)
    sources = catalog.registry()
    shop = sources["dk.localshop"]
    cache = cache_for(shop, tmp_path)
    assert cache == tmp_path / "plugins" / shop.id
    cache.mkdir(parents=True)
    (cache / "localshop.html").write_bytes((examples / "local_shop.html").read_bytes())
    selection = catalog.collector_selection(sources)
    day = datetime.now(ZoneInfo(shop.timezone)).date().isoformat()
    [row] = catalog.cached_offers(shop, day, selection)
    assert row["price"] == 1995 and row["store"] == "localshop"
    invalid = catalog.Offer(
        "bad",
        "foreign",
        "Demo",
        500,
        date.fromisoformat(day),
        "https://example.org",
        domain="groceries",
    )
    with pytest.raises(ValueError, match="invalid store"):
        catalog.validate(shop, [invalid], date.fromisoformat(day))
