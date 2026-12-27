import json

from market import Market, Scope
from products import enrich
from sources import salling_flyers as flyers
from test_market import DAY, food

URL = "https://avis.foetex.dk/naeste-uges-avis/uge-53/"
HEADER = "Gælder fra søndag d. 27. december til og med torsdag d. 31. december."
SINGLE = "Monster Energy 50 cl. ds. Flere varianter. Ekskl. embl. Pr. liter 32,- 16,-"
PLUS = "14,- Pr. liter 28,- Gælder kun med føtex plus appen "
GUAVA = "5056784919958"


def book(text):
    pages = [HEADER] + [""] * 26 + [text]
    return flyers.read_book("fotex", URL, json.dumps({"pageTexts": pages}), DAY)


def test_salling_public_flyer_selection_and_dates():
    links = [
        URL,
        URL + "?page=2",
        URL.replace("avis.", "bad."),
        URL + "file.js",
        URL.replace("https:", "http:"),
    ]
    assert list(
        flyers.linked_books("fotex", "".join(f'<a href="{s}">Avis</a>' for s in links))
    ) == [URL]
    assert flyers.cover_window(HEADER, DAY) == (DAY, "2026-12-31")
    assert flyers.cover_window(HEADER, "2027-01-01") is None
    assert flyers.cover_window(HEADER.replace("søndag", "mandag"), DAY) is None
    assert flyers.cover_window(
        "Priserne gælder fredag d. 25. december - fredag d. 1. januar", DAY
    ) == ("2026-12-25", "2027-01-01")


def test_crosscheck_regular_and_conditional_unit_prices():
    assert not list(flyers.drinks(SINGLE.replace("16,-", "15,-")))
    assert not list(flyers.drinks(SINGLE.replace("50 cl", "25 cl")))
    for prefix in ("", PLUS.replace("28,-", "26,-"), PLUS + "Andre varer "):
        assert "plus" not in next(flyers.drinks(prefix + SINGLE))
    case = "Red Bull 24x25 cl. ds. Flere varianter. Gælder kun lukkede forpakninger. Ekskl. embl. Pr. liter 33,17 Max. 2 rammer til denne pris 199,-"
    first, second = flyers.drinks(case + " " + PLUS + SINGLE)
    assert first["limit"] == 2 and first["count"] == 24
    assert second["plus"] == 1400 and second["price"] == 1600 and "limit" not in second
    assert not list(flyers.drinks(case.replace("24x", "")))
    bilka = "Coca-Cola sodavand 24x33 cl. ds. Original eller zero. Ekskl. embl. Pr. liter 8.71 17200901 FRIT VALG 69.- MAX. 6 RAMMER TIL DENNE PRIS"
    offer = next(flyers.drinks(bilka))
    assert offer["limit"] == 6 and offer["price"] == 6900


def test_checked_variants_survive_without_an_aggregator_and_never_grant_a_barcode(
    tmp_path,
):
    doc = book(PLUS + SINGLE)
    assert doc
    flyers.save(tmp_path / "fotex.json", [doc])
    rows = [
        food(
            "b1", "Monster Energidrik m. guavasmag sukkerfri", 1400, 500, codes=[GUAVA]
        )
    ]
    flyers.attach(rows, [], DAY, tmp_path)
    enrich(rows)
    index = Market(
        {
            "day": DAY,
            "items": rows,
            "stores": {"fotex": "Føtex", "b": "Other"},
            "dates": {"fotex": DAY, "b": DAY},
        }
    )
    scope = Scope(stores=("fotex",))
    (regular,) = index.search("monster ultra vice guava", scope)
    assert regular["price"] == 1600 and regular["deposit"] == 100
    assert regular["memberOffer"]["price"] == 1400
    assert regular["flyerLink"] == URL + "?page=28"
    assert not index.barcode(GUAVA, scope)
    assert index.barcode_flyers("0" + GUAVA, scope) == [regular]
    assert not index.barcode_flyers(GUAVA, Scope(channel="online", stores=("fotex",)))
    assert len(regular["flyerChoices"]) == 7
    assert index.alternatives(rows[0])["name_and_size"] == [regular]
    assert sorted(
        i["price"] for i in index.barcode_flyers(GUAVA, Scope(member=True))
    ) == [1400, 1600]
    assert not index.barcode_flyers("05060337502290")
    assert not any(i.get("memberOffer") for i in index.search("Monster Viking Berry"))
    assert not any(i["codes"] for i in rows[1:])
    later = []
    flyers.attach([], later, "2026-12-26", tmp_path)
    assert not later  # don't look ahead to a source we haven't seen yet
    doc["day"] = "2026-12-26"
    flyers.save(tmp_path / "fotex.json", [doc])
    now = []
    flyers.attach(now, later, "2026-12-26", tmp_path)
    assert len(later) == 10 and not now


def test_reviews_bound_to_the_exact_issue_page_format_and_prices():
    parsed = book(PLUS + SINGLE)
    assert parsed
    ad = parsed["ads"][0]
    assert flyers.verified_choices(parsed, ad)
    for field in ("starts", "ends", "store", "url"):
        assert not flyers.verified_choices({**parsed, field: "new"}, ad)
    for field in ("page", "ml", "price", "plus", "container", "label"):
        assert not flyers.verified_choices(parsed, {**ad, field: 0})


POTATO = "Babykartofler 700 g. Udenlandske. Pr. kg 25,71 18,-"
POTATO_PLUS = "16,- Pr. kg 22,86 Gælder kun med føtex plus appen"
BIMI = "Bimi 200 g. Udenlandske. Pr. kg 110,- 22,-"
BIMI_PLUS = "20,- Pr. kg 100,- Gælder kun med føtex plus appen"


def test_same_page_groceries_with_two_adjacent_badges(tmp_path):
    doc = book(f"{POTATO} {POTATO_PLUS} {BIMI} {BIMI_PLUS}")
    assert doc
    assert [(a["label"], a["price"], a["plus"]) for a in doc["ads"]] == [
        ("Babykartofler", 1800, 1600),
        ("Bimi", 2200, 2000),
    ]
    flyers.save(tmp_path / "fotex.json", [doc])
    rows = []
    flyers.attach(rows, [], DAY, tmp_path)
    assert len(rows) == 4
    price, plus = rows[:2]
    assert price["qty"] == 700 and price["unit"] == "g"
    assert price["printedRate"] == 2571 and plus["printedRate"] == 2286
    assert plus["member"] and plus["publicOffer"]["id"] == price["id"]
    assert price["memberOffer"]["id"] == plus["id"]
    assert not any(i["codes"] for i in rows)
    assert all(i["flyerLink"] == URL + "?page=28" for i in rows)


def test_conditional_badge_cannot_cross_columns_or_guess_between_equal_sizes():
    for text in [
        BIMI + " Andre varer " + BIMI_PLUS,
        BIMI + " " + BIMI_PLUS + " " + BIMI.replace("Bimi", "Broccoli"),
        BIMI + " " + POTATO_PLUS,
        BIMI_PLUS + " " + BIMI + " " + BIMI_PLUS,
    ]:
        assert not any("plus" in a for a in flyers.metric_ads(text, "fotex"))
    assert not any(
        "plus" in a for a in flyers.metric_ads(BIMI + " " + BIMI_PLUS, "bilka")
    )
    assert next(flyers.metric_ads(BIMI_PLUS + " " + BIMI, "fotex"))["plus"] == 2000


def test_reject_ranges_bad_units_and_conditional_terms():
    for text in [
        BIMI.replace("200 g", "150-200 g"),
        BIMI.replace("Pr. kg", "Pr. liter"),
        BIMI.replace("110,-", "109,99"),
        BIMI.replace("Udenlandske.", "Kun for medlemmer."),
        BIMI.replace("110,-", "max. 110,-"),
        "Bestil " + BIMI,
        "Fredag " + BIMI,
    ]:
        assert not list(flyers.metric_ads(text, "fotex")), text


def test_bilka_decimal_marks_multipacks_and_limits():
    text = "Creme Brûlée 2-pak 2 x 100 g. Pr. kg 140.- Pr. stk. 28.- 11352126 Tuborg Classic 30x33 cl. fl. Ekskl. embl. Pr. liter 10.61 FRIT VALG 105.- MAX. 6 KASSER TIL DENNE PRIS"
    dessert, beer = flyers.page_ads(text, "bilka")
    assert dessert["qty"] == 200 and dessert["unit"] == "g"
    doc = book(BIMI)
    row = flyers.offer(doc, {**dessert, "page": 3}, dessert["label"])
    assert row["packCount"] == 2 and row["reportedUnitG"] == 100 and "pieces" not in row
    assert (beer["price"], beer["limit"], beer["ml"], beer["count"]) == (
        10500,
        6,
        330,
        30,
    )
    assert len(list(flyers.page_ads(PLUS + SINGLE, "fotex"))) == 1


def test_reuse_secondary_id_and_correct_midnight_utc_start(tmp_path):
    doc = book(POTATO + " " + POTATO_PLUS)
    doc["day"] = "2026-12-26"
    flyers.save(tmp_path / "fotex.json", [doc])
    old = food(
        "fotex-avis-legacy",
        "Babykartofler · 700 g. Pr. kg 25,71",
        1800,
        700,
        unit="g",
        store="fotex",
        starts="2026-12-26",
        ends="2026-12-31",
        flyer=True,
    )
    now, later = [old], []
    flyers.attach(now, later, "2026-12-26", tmp_path)
    assert not now and len(later) == 2
    assert later[0]["id"] == old["id"] and later[0]["starts"] == DAY
    assert "25,71" not in later[1]["name"]
    assert not flyers.same_label("Rødvin · 750 ml", "Alkoholfri Rødvin")


def test_retail_format_exclusions_only_follow_the_printed_cover(tmp_path):
    limits = "Ikke alle varer føres i føtex food. Gælder ikke føtex Go og føtex City."
    assert not book(limits + " " + POTATO)["storeNotice"]
    pages = [HEADER + " " + limits, POTATO + " " + POTATO_PLUS]
    doc = flyers.read_book("fotex", URL, json.dumps({"pageTexts": pages}), DAY)
    assert doc and "føtex City" in doc["storeNotice"]
    flyers.save(tmp_path / "fotex.json", [doc])
    rows = []
    flyers.attach(rows, [], DAY, tmp_path)
    assert len(rows) == 2 and all(r["storeNotice"] == doc["storeNotice"] for r in rows)
