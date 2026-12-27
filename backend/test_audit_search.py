import json

import pytest

from audit_search import COOP, SUITE, benchmark, cases, matches_pack, represented
from flyer_replay import replay
from market import Market
from test_market import DAY, food


def test_suite_has_distinct_queries_and_meaningful_coverage():
    suite = json.loads(SUITE.read_bytes())
    queries = [q for _, q, _ in cases(suite)] + list(COOP)
    assert len(set(queries)) == len(queries) >= 400
    assert len(suite["flyers"]) >= 150
    assert len(suite["recurring"]) >= 50
    assert set(suite["aliases"]) <= set(queries)


def test_archive_replay_deduplicates_weeks_and_rejects_live_and_future_records():
    def offer(chain, start, end):
        return [chain, 0, 20, 40, "kg", start, end]

    archive = {
        "chains": ["Netto", "Føtex"],
        "names": ["Example Kaffe | 500 g"],
        "recs": [
            offer(0, "2026-12-07", "2026-12-12"),
            offer(0, "2026-12-08", "2026-12-12"),
            offer(1, "2026-12-07", "2026-12-12"),
            offer(0, "2026-12-14", "2026-12-19"),
            offer(0, "2026-12-21", DAY),
            offer(0, "2026-12-28", "2026-12-31"),
        ],
    }
    result = replay(
        archive, DAY, {"example": "example kaffe", "missing": "example kaffe"}
    )
    assert result["records"] == 4
    assert result["titles"] == {"example kaffe": 3}
    assert result["queries"]["example"]["found"] == 3
    assert len(result["queries"]["missing"]["missing"]) == 3
    with pytest.raises(ValueError, match="No expired"):
        replay(archive, "2026-01-01", {})


def test_benchmark_rejects_unrelated_or_mispriced_ad_replacements():
    ad = food(
        "a1",
        "Drink · 8 x 50 cl",
        7900,
        4000,
        pieces=8,
        flyer=True,
        groupOffer=True,
        family="drink",
        source="tilbudsugen",
    )
    shelf = dict(ad, id="a2", flyer=False, groupOffer=False)
    assert represented(ad, [shelf])
    for change in (
        {"price": 8000},
        {"store": "b"},
        {"qty": 500},
        {"family": "other"},
        {"member": True},
    ):
        assert not represented(ad, [dict(shelf, **change)])
    assert matches_pack(ad, "8x500ml")
    assert not matches_pack(dict(ad, pieces=4), "8x500ml")
    market = Market(
        {"day": DAY, "items": [ad, shelf], "stores": {"a": "A"}, "dates": {"a": DAY}}
    )
    report = benchmark(
        market, {"flyers": {"unrelated": "Drink"}, "packs": {"drink": "2x500ml"}}
    )
    assert report["empty"] == ["unrelated"]
    assert len(report["failures"]) == 2
