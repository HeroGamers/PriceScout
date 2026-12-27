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
