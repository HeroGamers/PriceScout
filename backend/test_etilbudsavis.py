import asyncio
import json

import pytest

from sources import etilbudsavis as eta

AD = {
    "source": "publication",
    "currency": "DKK",
    "id": "one",
    "publicationId": "book",
    "business": {"id": "chain"},
    "name": "Faxe Kondi eller    Pepsi Max*",
    "description": "24 x 33 cl. Literpris 8,71 + pant. Maks. 6 pakker pr. kunde. 1 pakke",
    "price": 69,
    "unitPrice": 8.71212,
    "validFrom": "2026-12-26T23:00:00+0000",
    "validUntil": "2026-12-31T22:59:59+0000",
    "link": "https://etilbudsavis.dk/365discount?offer=one",
}
DAY = "2026-12-28"


def test_offer():
    row = eta.parse(AD, "365discount", DAY)
    assert row and row["price"] == 6900 and row["qty"] == 7920 and row["unit"] == "ml"
    assert row["starts"] == "2026-12-27" and row["ends"] == "2026-12-31"
    assert row["packCount"] == 24 and row["limit"] == 6 and row["variants"]


@pytest.mark.parametrize(
    "override",
    [
        {"appPrice": 55},
        {"membershipPrice": 40},
        {"fromPrice": 1},
        {"currency": "SEK"},
        {"source": "business_product"},
        {"pieceCountGet": 3},
        {"unitPrice": 10},
        {"link": "https://example.org/"},
    ],
)
def test_exclusions(override):
    assert eta.parse(AD | override, "365discount", DAY) is None


def test_attach(tmp_path):
    row = eta.parse(AD, "365discount", DAY)
    assert row
    existing = dict(
        row, id="old", source="hverdag", name="Faxe Kondi eller Pepsi Max* · 24 stk."
    )
    del existing["link"], existing["limit"]
    items = [existing]
    upcoming = []
    (tmp_path / "offers-test.json").write_text(
        json.dumps(
            [
                row,
                dict(row, id="future", starts="2026-12-29"),
                dict(row, id="expired", ends="2026-12-27"),
                dict(row, id="small", qty=3960, packCount=12),
            ]
        )
    )
    eta.attach(items, upcoming, {}, {}, DAY, tmp_path)
    assert [r["id"] for r in items] == ["old", "small"]
    assert existing["limit"] == 6 and existing["link"] == AD["link"]
    assert [r["id"] for r in upcoming] == ["future"]


def test_pagination():
    offsets = []

    async def call(tool, **params):
        assert tool == "offers_search" and params["publicationIds"] == ["book"]
        offsets.append(params["offset"])
        return {
            "queries": [
                {
                    "offers": [dict(AD, validUntil="2099-12-31T22:59:59+0000")]
                    * (100 if params["offset"] == 0 else 1)
                }
            ]
        }

    assert len(asyncio.run(eta.collect(call, "365discount", "chain", "book"))) == 1
    assert offsets == [0, 100]


def test_shift_utc_midnight_into_upcoming(tmp_path):
    ad = eta.parse(AD, "365discount", "2026-12-26")
    assert ad
    existing = dict(ad, id="old", source="hverdag", starts="2026-12-26")
    items, upcoming = [existing], []
    (tmp_path / "offers-test.json").write_text(json.dumps([ad]))
    eta.attach(items, upcoming, {}, {}, "2026-12-26", tmp_path)
    assert not items and upcoming == [existing]
    assert existing["starts"] == "2026-12-27"


def test_only_grocery_weeklies():
    data = {
        "market": {"country": "DK"},
        "categories": [
            {
                "id": "groceries",
                "businesses": [
                    {
                        "name": "Netto",
                        "id": "business",
                        "publications": [
                            {"id": "one", "label": "Netto AU53"},
                            {"id": "two", "label": "Netto Nonfood Uge 53"},
                        ],
                    }
                ],
            }
        ],
    }
    assert list(eta.editions(data, ["netto"])) == [("netto", "business", "one")]
    assert not list(eta.editions(data, ["fotex"]))


def test_pack_rate_is_not_a_weight_purchase():
    cheese = {"name": "Ost · 200 g. Pr. kg 50,00", "variableWeight": True}
    meat = {
        "name": "Oksemørbrad · Kg-pris 159,90. Pris pr. ½ kg.",
        "variableWeight": True,
    }
    eta.check_terms(cheese)
    eta.check_terms(meat)
    assert "variableWeight" not in cheese and meat["variableWeight"]
