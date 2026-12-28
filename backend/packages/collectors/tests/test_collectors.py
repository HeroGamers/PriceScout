import json
import os
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import pytest
from pricescout_collectors import COLLECTORS, HtmlOffers
from pricescout_collectors.cli import main

FIXTURES = Path(__file__).parent / "fixtures"
DAY = date(2026, 12, 28)
ZONE = ZoneInfo("Europe/Copenhagen")


def write_fixture(tmp_path, store, day):
    path = tmp_path / f"{store}.html"
    fixture = "abc" if store == "abc" else "coop"
    path.write_bytes((FIXTURES / f"{fixture}.html").read_bytes())
    stamp = datetime(day.year, day.month, day.day, 12, tzinfo=ZONE).timestamp()
    os.utime(path, (stamp, stamp))
    return path


@pytest.mark.parametrize(
    "store", ["brugsen", "kvickly", "superbrugsen", "365discount", "abc"]
)
def test_cache_contract(store, tmp_path):
    c = COLLECTORS[f"dk.{store}"]
    write_fixture(tmp_path, store, DAY)
    [offer] = c.cached(tmp_path, DAY)
    assert offer.store == store and offer.price == 3995 and offer.currency == "DKK"
    assert offer.observed == DAY and c.capabilities == ("offers",)
    assert not c.cached(tmp_path, DAY - timedelta(days=1))
    assert c.cached(tmp_path, DAY + timedelta(days=1)) == [offer]
    assert bool(c.cached(tmp_path, DAY + timedelta(days=2))) == (store == "abc")
    assert not c.cached(tmp_path, DAY + timedelta(days=4))


def test_refresh_validates_and_reuses_response(tmp_path):
    collector = COLLECTORS["dk.brugsen"]
    today = datetime.now(ZONE).date()
    calls = []

    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(200, content=(FIXTURES / "coop.html").read_bytes())

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        rows = collector.collect(client, tmp_path, today)
        assert rows == collector.collect(client, tmp_path, today)
    assert calls == ["https://brugsen.coop.dk/"]
    assert rows[0].limit == 2


def test_bad_download_preserves_previous_cache(tmp_path):
    collector = COLLECTORS["dk.brugsen"]
    today = datetime.now(ZONE).date()
    path = write_fixture(tmp_path, "brugsen", today - timedelta(days=1))
    previous = path.read_bytes()
    with (
        httpx.Client(
            transport=httpx.MockTransport(lambda _: httpx.Response(200, text="<html>"))
        ) as client,
        pytest.raises(ValueError),
    ):
        collector.collect(client, tmp_path, today)
    assert path.read_bytes() == previous


def test_pause_after_refusal(tmp_path):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(429, headers={"Retry-After": "259200"})

    c = COLLECTORS["dk.abc"]
    start = time.time()
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(httpx.HTTPStatusError):
            c.collect(client, tmp_path, DAY)
        assert not c.collect(client, tmp_path, DAY)
    assert (
        len(calls) == 1
        and float((tmp_path / "abc.pause").read_text()) >= start + 259200
    )


def test_explicit_mode_and_offline_cli(monkeypatch, capsys):
    argv = ["pricescout", "collect", "dk.abc"]
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    monkeypatch.setattr(
        sys,
        "argv",
        [*argv, "--fixture", str(FIXTURES / "abc.html"), "--day", DAY.isoformat()],
    )
    main()
    row = json.loads(capsys.readouterr().out)
    assert row["ends"] == "2026-12-31" and row["price"] == 3995


def test_parser_cannot_cross_store_boundary():
    c = COLLECTORS["dk.abc"]
    assert isinstance(c, HtmlOffers)
    html = (FIXTURES / "abc.html").read_text()
    foreign = c.parse(html, DAY)
    broken = HtmlOffers("other", "Other", "https://example.org", lambda *_: foreign)
    with pytest.raises(ValueError, match="mismatched"):
        broken.parse(html, DAY)


def test_coverage_matrix(monkeypatch, capsys):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "pricescout",
            "collectors",
            "--market",
            "dk",
            "--provider",
            "Coop",
            "--domain",
            "groceries",
            "--channel",
            "physical",
            "--capability",
            "offers",
            "--json",
        ],
    )
    main()
    rows = json.loads(capsys.readouterr().out)
    assert {row["retailer"] for row in rows} == {
        "brugsen",
        "superbrugsen",
        "365discount",
        "kvickly",
    }
    assert all(row["market"] == "DK" and row["provider"] == "coop" for row in rows)


def test_combined_filters_before_live_lookup(monkeypatch, tmp_path):
    def fail(*args, **kwargs):
        pytest.fail("A mismatched source should never contact a retailer")

    monkeypatch.setattr(httpx.Client, "get", fail)
    for filters in (
        ["--market", "se"],
        ["--channel", "delivery"],
        ["--domain", "electronics"],
        ["--capability", "barcode"],
        ["--retailer", "abc", "--provider", "coop"],
        ["--provider", ""],
    ):
        monkeypatch.setattr(
            sys, "argv", ["pricescout", "collect", *filters, "--live", str(tmp_path)]
        )
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == 2


def test_select_multiple_cached_sources(monkeypatch, tmp_path, capsys):
    today = datetime.now(ZONE).date()
    for store in ("brugsen", "365discount"):
        write_fixture(tmp_path, store, today)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "pricescout",
            "collect",
            "--provider",
            "coop",
            "--domain",
            "groceries",
            "--cached",
            str(tmp_path),
        ],
    )
    main()
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert {row["store"] for row in rows} == {"brugsen", "365discount"}
    assert all(row["domain"] == "groceries" for row in rows)


def test_offer_domain_filter_on_mixed_page(monkeypatch, tmp_path, capsys):
    html = (FIXTURES / "coop.html").read_text()
    mixed = (
        html
        + html.replace("1234", "1235").replace("Eksempelkaffe", "Smart TV")
        + html.replace("1234", "1236").replace("Eksempelkaffe", "Kaffe kværn")
    )
    fixture = tmp_path / "mixed.html"
    fixture.write_text(mixed)
    argv = [
        "pricescout",
        "collect",
        "dk.brugsen",
        "--fixture",
        str(fixture),
        "--day",
        DAY.isoformat(),
    ]
    monkeypatch.setattr(sys, "argv", argv)
    main()
    assert [
        json.loads(line)["domain"] for line in capsys.readouterr().out.splitlines()
    ] == ["groceries", None, None]
    monkeypatch.setattr(sys, "argv", [*argv, "--domain", "groceries"])
    main()
    assert json.loads(capsys.readouterr().out)["id"] == "brugsen-1234"


def test_multidomain_source_does_not_assign_all_offers_to_every_domain():
    from dataclasses import replace

    from pricescout_collectors import Selection

    source = COLLECTORS["dk.brugsen"]
    assert isinstance(source, HtmlOffers)
    mixed = replace(source, domains=("groceries", "electronics"))
    [coffee] = mixed.parse((FIXTURES / "coop.html").read_text(), DAY)
    tv = replace(coffee, domain="electronics", name="Smart TV")
    groceries = Selection(domains=("groceries",))
    both = Selection(domains=("groceries", "electronics"))
    assert (
        groceries.matches(mixed)
        and groceries.accepts(coffee)
        and not groceries.accepts(tv)
    )
    assert both.accepts(tv) and both.accepts(coffee)
