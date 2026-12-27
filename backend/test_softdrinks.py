"""A named variant and an individual can are different from a search group."""

import pytest

import packs
from market import Market, Scope
from products import enrich, global_code, valid_gtin
from query import key, parse
from softdrinks import SUPPLIER
from test_market import DAY, food


def hits(rows, text):
    q = parse(text)
    assert q
    return [row["id"] for row in rows if q.accepts(row, key(row))]


def test_formats():
    for code, (pack, ref) in SUPPLIER.items():
        assert global_code(code) and valid_gtin(code)
        assert ref["url"].startswith("https://") and ".pdf#page=" in ref["url"]
        assert pack.count in {1, 4, 6, 8, 24}
        assert pack.container in {"can", "bottle"} and 200 <= pack.ml <= 2000
    assert "05740600992538" not in SUPPLIER  # outer carton, never a retail item


def test_barcode_can_complete_a_short_label_without_replacing_the_retailer_name():
    rows = [
        food("a1", "250 Ml. Coca Cola", 1200, 250, codes=["57095929"]),
        food("a2", "Coca Cola", 1200, 250, codes=["57095882"]),
        food("a3", "Coca-Cola Zero", 800, 1500, codes=["57112923"]),
        food("a4", "Coca Cola Original", 1200, 250, codes=["57095929"]),
    ]
    enrich(rows)
    assert rows[0]["name"] == "250 Ml. Coca Cola"
    assert rows[0]["drinkName"] == "Coca-Cola Zero"
    assert rows[0]["container"] == "bottle"
    assert "deposit" not in rows[0]  # bottle material not established
    assert hits(rows, "sukkerfri cola") == ["a1", "a3"]
    assert hits(rows, "Coke Original") == ["a2", "a4"]
    assert "packLabels" not in rows[3]
    assert rows[3]["variantConflict"] == "supplier"
    assert rows[2]["drinkName"] == "Coca-Cola Zero Koffeinfri"
    assert rows[2]["family"] != rows[0]["family"]


def test_all_codes_on_a_listing_must_agree_on_the_pack():
    cans = ["5740700982972", "5740700998485"]
    six = ["5740700982958", "5740700992605"]
    rows = [
        food("a1", "Coca cola · 33 cl / Zero Sugar", 250, 330, codes=cans),
        food("a2", "Coca cola · 1.98 LTR. / ZERO SUGAR, 6 PK.", 1500, 1980, codes=six),
        food("b1", "Coca-Cola Zero 24 x 33 cl", 6900, 7920, codes=["5740700982927"]),
        food("c1", "Coca-Cola Zero", 100, 330, codes=[cans[0], "5701872203005"]),
        food("c2", "Coca-Cola Zero", 150, 330, codes=[cans[0], "5741000158432"]),
    ]
    enrich(rows)
    assert len(rows[0]["packLabels"]) == len(rows[1]["packLabels"]) == 2
    assert rows[0]["containerSource"] == "supplier"
    assert not any(i.get("packLabels") or i.get("container") for i in rows[3:])
    assert hits(rows, "Coke Zero 6 dåser 33 cl") == ["a2"]
    assert hits(rows, "24-pak Coca Cola Zero 7,92 l") == ["b1"]
    market = Market(
        {
            "day": DAY,
            "stores": {s: s for s in "abc"},
            "dates": dict.fromkeys("abc", DAY),
            "items": rows,
            "upcoming": [],
        }
    )
    result = packs.comparison(market, rows[0], 24, Scope(), container="can")
    assert result
    assert result["product_path"] == "/?item=a1&pieces=24&container=can"
    plan = result["plans"][0]
    assert plan["with_deposit"] == 8400
    assert plan["parts"][0]["item_id"] == "a2"
    assert plan["parts"][0]["packs"] == 4
    assert plan["parts"][0]["deposit_source"] == "pant-rate"


@pytest.mark.parametrize(
    "extra",
    [
        {"sizeConflict": True},
        {"machineRead": True},
        {"variants": True},
        {"groupOffer": True},
        {"container": "bottle"},
        {"packCount": 2},
        {"pieces": 2, "pieceSize": 165},
    ],
)
def test_incomplete_or_conflicting_packs_cannot_inherit_a_deposit(extra):
    row = food("a", "Coca-Cola Zero", 250, 330, codes=["5740700982972"], **extra)
    enrich([row])
    assert "packLabels" not in row and "deposit" not in row


def test_never_replace_a_quoted_deposit_or_charge_again_on_wolt():
    for supplied, expected in [
        ({"deposit": 0}, 0),
        ({"deposit": 150}, 150),
        ({"source": "wolt"}, None),
    ]:
        row = food(
            "a", "Monster Energy", 1500, 500, codes=["5060337502900"], **supplied
        )
        enrich([row])
        assert row["container"] == "can"
        assert row.get("deposit") == expected
        if expected == 150:
            assert row["expectedDeposit"] == 100


def test_danish_group_search_keeps_versions_apart():
    rows = [
        food("a", "Pepsi Max", 800, 1500),
        food("b", "Coca-Cola Zero", 800, 1500),
        food("c", "Coca-Cola", 800, 1500),
        food("d", "Sodastream Coca-Cola Zero Sirup", 4800, 440),
        food("e", "Faxe Kondi 0 6X33 Cl Ds · 198 CL", 2400, 1980),
        food("f", "Faxe Kondi 0,5 L", 790, 500),
        food("g", "Faxe Kondi Booster 8 x 50 cl", 7900, 4000),
        food("h", "Red Bull Sugarfree", 1000, 250),
        food("i", "Red Bull Zero", 1000, 250),
        food("j", "Red Bull 8-pack", 8400, 2000),
        food("k", "Faxe Kondi Booster Free", 1400, 500),
        food("l", "Monster High legetøj", 3600, 250),
        food("m", "Energidrik sukkerfri", 700, 250),
        food("n", "Red Bull Summer Edition", 900, 250),
    ]
    enrich(rows)
    assert hits(rows, "cola") == ["a", "b", "c"]
    assert hits(rows, "cola uden sukker") == ["a", "b"]
    assert hits(rows, "coke zero") == ["b"]
    assert hits(rows, "6 faxekondi 0 kalorier") == ["e"]
    assert hits(rows, "Faxe Kondi original") == ["f"]
    assert hits(rows, "Faxe Kondi Booster") == ["g", "k"]
    assert hits(rows, "Redbull sugar free") == ["h"]
    assert hits(rows, "8 Red Bull 250 ml") == ["j"]
    assert hits(rows, "8 x 25 cl Red Bull") == ["j"]
    assert hits(rows, "sukkerfri energidrikke") == ["h", "i", "k", "m"]
    assert "drinkName" not in rows[-1]


def test_original_can_be_identified_without_assuming_that_all_monsters_are_original():
    rows = [
        food("a", "Monster Energy", 1000, 500, codes=["5060337502900"]),
        food("b", "Monster Energy 8 x 0,5 l", 7995, 4000, codes=["5060947547599"]),
        food("c", "Monster Energy", 950, 500),
        food("d", "Monster Energy", 1500, 568, codes=["5060751210313"]),
        food("e", "Monster Energy New Edition", 800, 500, codes=["5060337502900"]),
        food("f", "Energidrik", 800, 500, codes=["5060337502900"]),
    ]
    enrich(rows)
    assert hits(rows, "monster original") == ["a", "b", "d"]
    assert hits(rows, "monster mega") == ["d"]
    assert rows[1]["pieces"] == 8 and rows[1]["deposit"] == 800
    assert not packs.eligible(rows[3], rows[0]["family"], 500)
    assert not any(rows[n].get("packLabels") for n in (2, 4, 5))
