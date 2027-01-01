import json

import flyer_history
import source_health
from audit_search import source_impact
from market import Market
from sources import bilkatogo
from test_market import DAY, food


def test_branch_prices_limits_and_same_sku_history(tmp_path):
    store = {
        "price": 800,
        "inStock": True,
        "offerMax": 12,
        "offerDescription": "Skarp pris",
        "unitsOfMeasureShowPrice": 533,
    }
    hit = {
        "objectID": "123",
        "name": "Pepsi Max",
        "brand": "Pepsi",
        "netcontent": "1.5 l",
        "storeData": {"a": store},
    }
    for change in (
        {"price": 799},
        {"offerMax": 1},
        {"multipromo": "2 for 1"},
        {"unitsOfMeasureShowPrice": 800},
    ):
        assert (
            bilkatogo.observation(
                dict(hit, storeData={"a": store, "b": dict(store, **change)})
            )
            is None
        )
    assert bilkatogo.observation(dict(hit, cpOffer=True)) is None
    path = tmp_path / "cache.json"
    path.write_text(json.dumps({"day": DAY, "pages": [{"hits": [hit, hit]}]}))
    row = food(
        "bilkatogo-123",
        "Pepsi Max",
        999,
        1500,
        store="bilkatogo",
        h=[["20261226", 999]],
    )
    items = [row]
    bilkatogo.attach(items, {}, {}, DAY, path)
    assert len(items) == 1 and row["h"] == [["20261227", 800], ["20261226", 999]]
    assert row["limit"] == 12 and row["online"] and row["source"] == "bilkatogo-live"
    items = []
    bilkatogo.attach(items, {}, {}, "2026-12-29", path)
    assert not items
    wrong = food("bilkatogo-123", "Pepsi Max", 999, 500, store="bilkatogo")
    bilkatogo.attach([wrong], {}, {}, DAY, path)
    assert wrong["price"] == 999


def test_ad_archive_idempotent_expiry_members_and_backfill(tmp_path):
    folder = tmp_path / "benchmark"
    folder.mkdir()
    raw = {
        "chains": ["Netto"],
        "names": ["Råstoff | 70 cl"],
        "recs": [[0, 0, 89, 0, "l", "2026-12-01", "2026-12-10"]],
    }
    (folder / "tilbud-2026.json").write_text(json.dumps(raw))
    ad = food(
        "a",
        "Råstoff",
        8800,
        700,
        source="salling-flyer",
        member=True,
        limit=2,
        starts=DAY,
        ends=DAY,
        flyer=True,
    )
    for _ in range(2):
        flyer_history.record(tmp_path, DAY, [ad, dict(ad, id="b", flyer=False)])
    assert flyer_history.read(tmp_path, DAY) == 1
    assert flyer_history.read(tmp_path, DAY, "raastoff", "netto")[0]["price"] == 8900
    assert flyer_history.read(tmp_path, "2026-12-28") == 2
    latest = flyer_history.read(tmp_path, "2026-12-28", "rastoff", limit=1)[0]
    assert latest["terms"]["member"] and latest["terms"]["limit"] == 2
    assert not flyer_history.read(tmp_path, DAY, "--%")


def test_source_fallback_counts_before_collapse_and_channel_split():
    shelf = food("a", "Milk", 900, 1000, store="netto")
    direct = dict(shelf, id="b", source="direct")
    market = Market(
        {
            "day": DAY,
            "items": [
                shelf,
                direct,
                dict(shelf, id="c", online=True),
                dict(shelf, id="d", member=True),
            ],
            "stores": {"netto": "Netto"},
            "dates": {"netto": DAY},
        }
    )
    totals = source_health.coverage(market)["totals"]
    assert (
        totals["current"] == 4
        and totals["in_store"] == 2
        and totals["in_store_aggregated"] == 1
    )
    impact = source_impact({"milk": [shelf, direct], "other": [shelf]})
    assert impact["without_dagligepriser"]["empty"] == ["other"]


def test_source_health_distinguishes_silence_from_ended_offers():
    shelf = food("a", "Milk", 900, 1000, store="netto", sourceDay="2026-12-19")
    market = Market(
        {
            "day": DAY,
            "items": [
                shelf,
                dict(shelf, id="b", source="direct", sourceDay="2026-12-20"),
                dict(shelf, id="c", store="other", source="direct", sourceDay=None),
                dict(shelf, id="d", ends="2026-12-26"),
            ],
            "stores": {"netto": "Netto", "other": "Other"},
            "dates": {"netto": DAY, "other": "2026-12-18"},
        }
    )
    report = source_health.coverage(market)
    assert report["freshness"] == {"freshDays": 3, "visibleDays": 7}
    assert report["totals"]["aged_out"] == 2
    assert report["totals"]["stale"] == report["totals"]["current"] == 1
    assert report["stores"][1]["current"] == report["stores"][1]["stale"] == 0
    assert {r["store"]: r["aged_out"] for r in report["stores"]} == {
        "netto": 1,
        "other": 1,
    }
    assert {r["source"]: r["aged_out"] for r in report["feeds"]} == {
        "dagligepriser": 1,
        "direct": 1,
    }


def test_change_flags_do_not_mix_skus_or_sources():
    rows = [food(f"a{i}", "Cola", 1000, 1000) for i in range(55)]
    review = source_health.changes(
        {"day": DAY, "items": rows},
        [
            dict(rows[0], qty=750),
            dict(rows[1], price=4000),
            dict(rows[2], price=3000, source="other"),
        ],
    )
    assert [r["reason"] for r in review["examples"]] == ["pack", "price"]
    assert review["coverage_losses"] == [{"source": "a", "before": 55, "after": 2}]


def test_public_pdf_requires_matching_unit_rate_price_and_window(tmp_path):
    from sources import print_flyers as printed

    cover = "Gælder søndag den 27. december til og med fredag den 1. januar."
    page = "Irma rejer\nDybfrost. 150 g.\nKg-pris 193,33. 1 pose. 29, -"
    text = "\f".join(
        [
            cover,
            page,
            "Medlemspris\n" + page,
            page.replace("193,33", "133,33"),
            page.replace("150 g", "100-150 g"),
        ]
    )
    book = printed.parse(text, "brugsen", DAY)
    assert book["ends"] == "2027-01-01"
    assert len(book["offers"]) == 1
    assert book["offers"][0]["page"] == 2
    (tmp_path / "brugsen.json").write_text(json.dumps(dict(book, edition="example")))
    items = []
    printed.attach(items, [], {}, {}, DAY, tmp_path)
    assert len(items) == 1 and items[0]["price"] == 2900 and items[0]["qty"] == 150
    assert items[0]["codes"] == [] and items[0]["source"] == "print-flyer"
    row: dict = dict(items[0], source="tilbudsugen", starts="2026-12-26")
    printed.attach([row], [], {}, {}, DAY, tmp_path)
    assert row["starts"] == DAY and row["alsoFrom"] == "tilbudsugen"
    assert row["printEvidence"]["flyerPage"] == 2
    expired = []
    printed.attach(expired, [], {}, {}, "2027-01-02", tmp_path)
    assert not expired


def test_netto_publication_uses_danish_dates_and_confirms_existing_price(tmp_path):
    from sources import print_flyers as printed

    html = '"leaflets":[{"catalog":{"all_stores":true,"id":"example","run_from":"2026-12-26T23:00:00+0000","run_till":"2026-12-31T22:59:59+0000"}}]'
    uid, dates = printed.publication("netto", html, DAY)
    book = printed.parse(
        "MonsterEnergy\n50 cl. + pant.\nPr.liter28,00\n14. -", "netto", DAY, dates
    )
    assert book["starts"] == DAY
    (tmp_path / "netto.json").write_text(json.dumps(dict(book, edition=uid)))
    row = food(
        "n",
        "Monster Energy",
        1400,
        500,
        store="netto",
        flyer=True,
        sale=True,
        starts=DAY,
        ends="2026-12-31",
    )
    other = dict(row, id="other", qty=330)
    items = [row, other]
    printed.attach(items, [], {}, {}, DAY, tmp_path)
    assert len(items) == 2 and "printEvidence" not in other
    assert row["printEvidence"]["edition"] == "example"


def test_pdf_collector_reuses_edition_and_drops_download_url(tmp_path, monkeypatch):
    import httpx

    from sources import print_flyers as printed

    requests = []

    def handler(request):
        requests.append(request.url.host)
        if request.url.host == "brugsen.coop.dk":
            return httpx.Response(
                200,
                text="<div class=incito-wrapper data-publication-id=OTHER1></div><div data-publication-id=ABC123 class=shopgun-wrapper>",
            )
        if request.url.host == "squid-api.tjek.com":
            assert request.url.path == "/v2/catalogs/ABC123/download"
            return httpx.Response(
                200,
                json={
                    "pdf_url": "https://sgn-prd-assets.s3.eu-west-1.amazonaws.com/uploads/book?temporary=1"
                },
            )
        return httpx.Response(200, content=b"%PDF-1.6")

    def read(*args, **kwargs):
        assert kwargs["input"] == b"%PDF-1.6"
        return printed.subprocess.CompletedProcess(
            args,
            0,
            stdout="Gælder søndag den 27. december til og med fredag den 1. januar.\fIrma rejer\n150 g. Kg-pris 193,33. 29, -".encode(),
        )

    monkeypatch.setattr(printed.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(printed.shutil, "which", lambda binary: "pdftotext")
    monkeypatch.setattr(printed.subprocess, "run", read)
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        printed.collect(client, "brugsen", DAY, tmp_path)
        path = tmp_path / "brugsen.json"
        assert "temporary" not in path.read_text()
        assert json.loads(path.read_bytes())["offers"][0]["price"] == 2900
        printed.os.utime(path, (1, 1))
        printed.collect(client, "brugsen", DAY, tmp_path)
        assert (
            requests.count("squid-api.tjek.com") == 1
            and requests.count("brugsen.coop.dk") == 2
        )


def test_retailer_dates_survive_missing_pdf_and_only_narrow_matching_editions(
    tmp_path, monkeypatch
):
    import httpx
    import pytest

    import extra
    from sources import print_flyers as printed

    html = """Avisen gælder fra søndag den 27. december<br>til og med torsdag den 31. december 2026
    <div class="shopgun-wrapper" data-publication-id="test365"></div>"""

    def respond(request):
        if request.url.host == "365discount.coop.dk":
            return httpx.Response(200, text=html)
        return httpx.Response(404)

    monkeypatch.setattr(printed.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(printed.shutil, "which", lambda binary: "pdftotext")
    with (
        httpx.Client(transport=httpx.MockTransport(respond)) as client,
        pytest.raises(ValueError, match="404"),
    ):
        printed.collect(client, "365discount", DAY, tmp_path)
    windows = printed.windows(tmp_path)
    doc = {
        "chain": "365discount",
        "updated": DAY,
        "fields": ["navn", "beskrivelse", "pris", "fra", "til", "tilbudId", "avisId"],
        "items": [
            [
                "Cola",
                "Maks. 6 pakker pr. kunde",
                69,
                "2026-12-26",
                "2026-12-31",
                "1",
                "test365",
            ]
        ],
    }
    assert not list(extra.flyers([doc], "2026-12-26", windows=windows))
    (row,) = extra.flyers([doc], "2026-12-26", windows=windows, include_future=True)
    assert row["starts"] == DAY and row["limit"] == 6
    doc["items"][0][-1] = "different"
    assert (
        next(extra.flyers([doc], "2026-12-26", windows=windows))["starts"]
        == "2026-12-26"
    )
