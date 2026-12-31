"""Regression cases for common short Danish ingredient queries."""

import pytest

from market import Market
from planner import Basket, quote_basket
from pricing import same_code
from products import enrich
from query import DRINKS, STAPLES, parse

DAY = "2026-12-27"


def index(names):
    rows = [
        {
            "id": str(i),
            "name": n,
            "store": "test",
            "price": price,
            "unit": unit,
            "qty": qty,
            "codes": [],
            "h": [["20261227", price]],
        }
        for i, (n, price, qty, unit) in enumerate(names)
    ]
    enrich(rows)
    return Market(
        {"items": rows, "stores": {"test": "Test"}, "dates": {"test": DAY}, "day": DAY},
        DAY,
    )


@pytest.mark.parametrize(
    ("q", "proper", "other", "dim"),
    [
        ("ris", "Langkornet ris", "Fast lav pris · Koldskål", "g"),
        ("ris", "Basmatiris", "Ris a la mande", "g"),
        ("jasmin ris", "Jasminris", "Kylling med jasminris", "g"),
        ("jasminris", "Thai Jasmine Rice 1 kg", "Jasmine rice flour", "g"),
        ("ris", "Golden Lily Premium Sushi Rice", "Brown rice noodles", "g"),
        ("ris", "Red cargo rice", "Rice vermicelli", "g"),
        ("ris", "Økologisk Brown Rice", "Økologisk Brown Rice Miso 250g", "g"),
        ("ris", "Parboiled ris", "Glutenfri ris spaghetti 400 g", "g"),
        ("ris", "Tosya ris", "Ris Macaroni 500 g", "g"),
        ("sushi ris", "Sushiris 1 kg", "Sushi box med ris", "g"),
        ("risnudler", "Rice noodles", "Glutinous rice flour", "g"),
        ("rice noodles", "Risnudler", "Instant nudler med karry", "g"),
        ("nudler", "Udon nudler", "Wokret med nudler", "g"),
        ("nudler", "Suppenudler", "Tomatsuppe med suppenudler", "g"),
        ("coconut milk", "Kokosmælk 17%", "Karrysuppe m. kokosmælk", "ml"),
        ("kokosmælk", "Coconut Milk", "Sojadrik med kokosmælk", "ml"),
        ("sojasovs", "Light soy sauce", "Tonkatsu sauce · sojasauce", "ml"),
        ("soyasauce", "Kikkoman Sojasauce", "Wokret med sojasauce", "ml"),
        ("kylling", "Hel kylling", "Hundepaté m. kylling", "g"),
        ("whole chicken", "Hel kylling", "Hele kyllingelår", "g"),
        ("hel kylling", "Hel gårdkylling", "Hel kyllingefilet", "g"),
        ("onions", "Danske løg", "Løgchips", "g"),
        ("salted butter", "Saltet smør", "Usaltet smør", "g"),
        ("unsalted butter", "Smør usaltet", "Smør saltet", "g"),
        ("saltet smør", "Smør saltet", "Smør saltet eller usaltet", "g"),
        ("kyllingefilet", "Kyllingebrystfilet", "Kattemad med kylling", "g"),
        ("mælk", "Minimælk 0,4%", "Håndsæbe m. mælk og oliven", "ml"),
        ("minimælk", "Mini mælk", "Kakaomælk", "ml"),
        ("æg", "Frilandsæg M/L", "Trusseindlæg", ""),
        ("æg", "Dava Skrabeæg", "Spaghetti m. 20% æg", "g"),
        ("æg", "Økologiske æg", "Kinder Æg", "g"),
        ("sukker", "Dansukker sukker", "Cornflakes uden tilsat sukker", "g"),
        ("pasta", "Fusilli", "Færdigret pasta bolognese", "g"),
        ("kaffe", "Kaffe formalet", "Kaffecreme i portioner", "g"),
        (
            "agurker",
            "Agurk · 1 stk.",
            "FaceFacts Cucumber Mask · Ansigtsmaske med agurk",
            "",
        ),
        ("pærer", "Conference pære", "LED pærer", "g"),
        ("avocado", "Spisemodne avocadoer", "Avocado i tern", "g"),
        ("bananer", "Bananer", "Bananer · Grødsmoothie", "g"),
        ("bananer", "Änglamark økologiske bananer", "Yoggi Letyog. Pære/Banan", "g"),
        ("økologisk banan", "Bananer øko.", "Bananer i pose", "g"),
        ("tomater", "Blommetomater", "Makrel i tomat", "g"),
        ("tomater på dåse", "Hakkede tomater", "Tomater", "g"),
        ("tomater", "Tomater på stilk", "Tomat passata", "g"),
        ("kartofler", "Bagekartofler", "Kartofler i glas", "g"),
        ("løg", "Skalotteløg", "Karamelliseret løg og hvidløg", "g"),
        ("havregryn", "Havregryn finvalsede", "Morgenknas med havregryn", "g"),
        ("øl", "Grøn Tuborg Pilsner", "Røde pølser", "ml"),
        ("øl", "Carlsberg Pilsner", "Tuborg Appelsinsodavand", "ml"),
        ("øl", "Royal Classic", "Ginger Beer", "ml"),
        ("ipa", "Anarkist India Pale Ale", "Pilsner i multipak", "ml"),
        ("pilsner", "Pilsner 4,6%", "Pilsner 0.0%", "ml"),
        ("alkoholfri øl", "IPA alkoholfri", "Alkoholfri Rosé", "ml"),
        ("øl 0,0 %", "Tuborg 0,0%", "Tuborg alkoholfri", "ml"),
        ("0,0 øl", "Heineken 0.0%", "Specialøl 0,5% alkoholfri", "ml"),
        ("whiskey", "Single Malt Whisky", "Bourbon Vanilla Is", "ml"),
        ("whisky", "Rye whiskey", "Limfjordsporter Whisky", "ml"),
        ("rom", "Bacardi Spiced Rum", "Madkasse med 3 rum", "ml"),
        ("rom", "Hvid rom", "Luksus Glögg m. rom", "ml"),
        ("vodka", "Smirnoff Vodka", "Smirnoff Vodka Crush", "ml"),
        ("gin", "Dry Gin", "Royal Club Gin & Grapefruit", "ml"),
        ("gin", "London Gin", "Gin og tonic", "ml"),
        ("gin", "Gin", "Alkoholfri Gin 0,0", "ml"),
        ("snaps", "Aalborg Akvavit", "Drik med snaps og juice", "ml"),
    ],
)
def test_category_word_does_not_make_an_ingredient(q, proper, other, dim):
    db = index([(proper, 1600, 1000, dim), (other, 100, 1000, dim)])
    assert [r["name"] for r in db.search(q)] == [proper]


def test_price_per_egg_and_whole_cartons():
    db = index(
        [
            ("Økologiske æg 6 stk. Maks. 2 stk. pr. kunde", 1800, 0, ""),
            ("Frilandsæg 10 stk", 2000, 0, ""),
            ("Dava Skrabeæg 8-10 stk", 1500, 0, ""),
            ("Skrabeæg M/L · Maks. 6 stk pr. kunde", 1150, 0, ""),
        ]
    )
    ordered = db.search("æg", sort="unit")
    assert [x.get("packCount") for x in ordered] == [10, 6, None, None]
    assert db.render(ordered[0])["unit_basis"] == "stk"
    assert db.render(ordered[0])["unit_price"] == 200
    assert db.render(ordered[-1])["unit_price"] is None
    assert db.search("æg 10 stk") == ordered[:1]
    assert db.search("økologiske æg") == ordered[1:2]
    code = ["5741000123676"]
    assert not same_code({**ordered[0], "codes": code}, {**ordered[1], "codes": code})
    request = Basket.model_validate(
        {"lines": [{"id": "eggs", "query": "æg", "unit": "piece", "amount": 12}]}
    )
    quote = quote_basket(db, request)["best"]
    assert quote["total"] == 3600 and quote["assignments"][0]["packs"] == 2


def test_vocabulary_matches_api():
    for phrase, (kind, word) in STAPLES.items():
        spec = parse(phrase)
        assert spec and spec.kinds == (kind,) and spec.q == word
    for phrase, (kind, form, *strict) in DRINKS.items():
        spec = parse(phrase)
        assert spec and spec.kinds == (kind,) and spec.form == form
        assert spec.zero_only == bool(strict)


def test_english_grocery_queries_keep_sizes_and_limits():
    assert parse("canned asparagus") == parse("asparges på dåse")
    assert parse("minced meat") == parse("ground meat") == parse("hakket kød")
    assert parse("minced beef max 12%") == parse("hakket oksekød maks 12 %")
    assert parse("ground beef 400 g") == parse("hakket oksekød 400 g")
    assert parse("24 cans Pepsi Max 33 cl") == parse("24 dåser Pepsi Max 33 cl")
    assert parse("2 bottles Pepsi Max 1.5 l") == parse("2 flasker Pepsi Max 1,5 l")
    assert parse("salted butter 200 g") == parse("smør saltet 200 g")


def test_generic_mince_can_include_pork_but_specific_beef_cannot():
    db = index(
        [
            ("Hakket oksekød 4-7%", 2900, 400, "g"),
            ("Hakket grisekød", 2200, 400, "g"),
            ("Hakket persille", 1700, 400, "g"),
        ]
    )
    assert {r["id"] for r in db.search("minced meat")} == {"0", "1"}
    assert [r["id"] for r in db.search("minced beef")] == ["0"]


def test_list_keeps_specialty_onions_separate_from_plain_onions():
    db = index(
        [
            ("Danske løg", 1200, 1000, "g"),
            ("Forårsløg i bundt", 799, 0, ""),
            ("Rødløg", 800, 500, "g"),
            ("Skalotteløg", 1000, 250, "g"),
        ]
    )
    assert len(db.search("onions")) == 4
    for query, wanted in [
        ("onions", "0"),
        ("løg", "0"),
        ("spring onions", "1"),
        ("red onions", "2"),
        ("shallots", "3"),
    ]:
        request = Basket.model_validate({"lines": [{"id": "veg", "query": query}]})
        plan = quote_basket(db, request)["best"]
        assert plan["assignments"][0]["id"] == wanted


def test_beer_price_order_and_explicit_strength_across_labels():
    db = index(
        [
            ("IPA 4,6% 6-pak", 4200, 1980, "ml"),
            ("IPA 5.2% 33 cl", 950, 330, "ml"),
            ("IPA 0.0% 6-pak", 4500, 1980, "ml"),
            ("IPA alkoholfri 0,5%", 700, 330, "ml"),
            ("Øl 20% rabat", 3000, 330, "ml"),
        ]
    )
    assert [r["abv"] for r in db.search("IPA", sort="unit")] == [4.6, 5.2]
    assert db.search("IPA 6 × 33 cl")[0]["pieces"] == 6
    assert [r["abv"] for r in db.search("alkoholfri IPA")] == [0.5, 0]
    assert [r["abv"] for r in db.search("0,0 % øl")] == [0]
    assert "abv" not in db.rows["4"]
    a = dict(db.rows["2"], codes=["5741000123676"])
    b = dict(db.rows["0"], codes=a["codes"], store="b", name="IPA")
    b.pop("abv")
    enrich([a, b])
    assert b["kind"] == "beer-free" and b["freeSource"] == "gtin"
    assert "abv" not in b
    zero = parse("øl 0,0 %")
    assert zero and not zero.accepts(b, "ipa")


def test_disputed_strength_or_can_counts_never_supply_cross_store_evidence():
    db = index(
        [
            ("Tuborg Classic", 875, 330, "ml"),
            ("Tub. Classic 6-pak Hi-Cone · 33 cl", 950, 330, "ml"),
            ("IPA 0.0%", 1200, 330, "ml"),
            ("IPA 4.6%", 770, 330, "ml"),
        ]
    )
    clear, suspect, free, ipa = db.current
    assert suspect["sizeConflict"] and not suspect["qty"] and not suspect.get("pieces")
    for r in [clear, suspect]:
        r["codes"] = ["5740700999833"]
    for r in [free, ipa]:
        r["codes"] = ["5741000123676"]
    enrich([clear, suspect, free, ipa])
    assert not clear.get("pieces") and not same_code(clear, suspect)
    assert free["strengthConflict"] and ipa["strengthConflict"]
    assert not same_code(free, ipa) and not free.get("kind") and not ipa.get("kind")


def test_loose_produce_needs_a_declared_piece_count():
    db = index(
        [
            ("Bananer · 1 stk.", 250, 0, ""),
            ("Bananer 4 pak øko", 900, 0, ""),
            ("Bananer · 1 kg", 750, 1000, "g"),
            ("Bananer · 1 BDT.", 350, 0, ""),
            ("Bananer · Maks. 4 stk. pr. kunde", 100, 0, ""),
        ]
    )
    assert [db.rows[str(i)].get("packCount") for i in range(5)] == [
        1,
        4,
        None,
        None,
        None,
    ]
    request = Basket.model_validate(
        {"lines": [{"id": "bananas", "query": "bananer", "amount": 3, "unit": "piece"}]}
    )
    assert quote_basket(db, request)["best"]["total"] == 750


def test_danish_spellings_and_accents_preserve_filters():
    market = index(
        [
            ("Rødgrød · Æble Café", 1300, 500, "g"),
            ("Rødgrød · Æble Café", 2100, 700, "g"),
            ("Rå saft", 500, 100, "ml"),
        ]
    )
    for q in [
        "rødgrød æble café",
        "rodgrod aeble cafe",
        "roedgroed able cafe",
        "RÖDGRÖD ÆBLE CAFE\u0301",
        "rōdgrõd àble café",
        "ròdgród aeble cafe",
    ]:
        assert [r["id"] for r in market.search(q + " 500 g")] == ["0"]
    for q in ("raa saft", "ra saft", "rå saft"):
        assert [r["id"] for r in market.search(q)] == ["2"]
    for name in ("sodmalk", "soedmaelk", "sodmaelk", "soedmalk", "södmælk"):
        assert parse(name) == parse("sødmælk")
    assert parse("hakket oksekoed") == parse("hakket oksekød")
    assert parse("smor") == parse("smør") == parse("smoer")
