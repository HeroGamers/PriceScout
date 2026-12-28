"""Reduced offer fields from a supplied 365discount section, with layout omitted."""

import json

import pytest

from sources import incito

CATALOG = {
    "id": "3-lbH9EQ",
    "dealer_url": "https://365discount.coop.dk",
    "types": ["incito"],
    "all_stores": True,
    "run_from": "2026-12-26T23:00:00+0000",
    "run_till": "2026-12-31T22:59:59+0000",
}


def card(uid, title, description, amount, printed):
    return {
        "role": "offer",
        "id": uid,
        "accessibility_label": f"{title}, DKK {amount}",
        "child_views": [
            {
                "view_name": "HTMLView",
                "child_views": [
                    {"view_name": "TextView", "text": t}
                    for t in (title, description, printed)
                ],
            }
        ],
    }


SECTION = {
    "child_views": [
        {"view_name": "TextView", "text": "Maks. 3 pakker pr. kunde"},
        {
            "child_views": [
                card(
                    "1117800",
                    "Breezer dåse, COOP Ready to drink, Royal Club, Shaker eller Smirnoff ice*",
                    "25-33 cl. Literpris maks. 20,00 + pant. Maks. 24  flasker/dåser pr. kunde. 1 flaske/dåse",
                    "5",
                    "5,-",
                ),
                card(
                    "1117659",
                    "Faxe Kondi eller                   Pepsi Max*",
                    "24 x 33 cl. Literpris 8,71 + pant. Maks. 6 pakker pr. kunde. 1 pakke",
                    "69",
                    "69,-",
                ),
                card(
                    "1117658",
                    "Coop oksemørbrad                         uden bimørbrad*",
                    "Frost. Kg-pris 159,90.\nMaks. 2 stk. pr. kunde.\nPris pr. ½ kg.",
                    "79.95",
                    "7995",
                ),
                card(
                    "1117657",
                    "Carte D'Or Vanilje, chokolade, salted caramel eller bailey is*",
                    "Dybfrost. 825-1000 ml.\nLiterpris maks. 30,30. 1 stk.",
                    "25",
                    "25,-",
                ),
            ]
        },
    ]
}


def test_section():
    book = incito.parse(CATALOG, [SECTION, SECTION])
    assert (book["starts"], book["ends"]) == ("2026-12-27", "2026-12-31")
    drinks, cola, beef, ice = book["offers"]
    assert drinks["qty"] == ice["qty"] == 0 and drinks["limit"] == 24
    assert (cola["price"], cola["qty"], cola["packCount"], cola["limit"]) == (
        6900,
        7920,
        24,
        6,
    )
    assert (beef["price"], beef["qty"], beef["limit"]) == (7995, 500, 2)
    assert beef["variableWeight"] and beef["checkedRate"]


def test_reject_conflicts_and_unrelated_edition(tmp_path):
    assert (
        incito.parse_offer(card("a", "Milk", "1 liter. Literpris 8,00", "8", "9,-"))
        is None
    )
    with pytest.raises(ValueError):
        incito.parse(dict(CATALOG, all_stores=False), [SECTION])
    book = incito.parse(CATALOG, [SECTION])
    (tmp_path / "book.json").write_text(json.dumps(book))
    row: dict = {
        "name": "Faxe Kondi eller Pepsi Max · 24 x 33 cl",
        "price": 6900,
        "store": "365discount",
        "starts": book["starts"],
        "ends": book["ends"],
        "flyer": True,
        "qty": 7920,
        "unit": "ml",
    }
    other = [
        dict(row, member=True),
        dict(row, qty=330),
        dict(row, price=6800),
        dict(row, store="brugsen"),
        dict(row, limit=4),
        dict(row, starts="2026-12-26"),
    ]
    incito.attach([row, *other], [], book["starts"], tmp_path)
    assert row["limit"] == 6 and row["incitoEvidence"]["offer"] == "1117659"
    assert not any("incitoEvidence" in r for r in other)
