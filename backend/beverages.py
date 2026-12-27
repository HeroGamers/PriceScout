"""Danish beer and spirit categories from measurable retail labels.

Style is a browsing aid. Neither a style nor a strength identifies a product.
Keep an explicit 0.0% declaration separate from a free-from shelf label.
"""

import re

BEER_SHELVES = {
    "øl",
    "specialøl",
    "pilsner",
    "lager & classic",
    "ipa & pale ale",
    "alkoholfrie øl",
    "hvedeøl",
    "mørke øl",
}
BEER = re.compile(
    r"\b(?:øl|ølpakke|specialøl|juleøl|påskeøl|pils(?:ner)?|hvedeøl|weissbier|"
    r"weizen(?:bier)?|wheat beer|witbier|weissbr|ipa|neipa|sipa|dipa|ale|lager|"
    r"stout|porter|limfjordsporter|julebryg|påskebryg|bock|beer|radler|bryghus|"
    r"heineken|carlsberg|tuborg|royal (?:classic|pilsner|export)|leffe|"
    r"warsteiner|kronenbourg|guinness|clausthaler|1664 blanc|"
    r"corona (?:extra|cero)|stella artois|anarkist|pilsener)\b"
)
REJECT_BEER = re.compile(
    r"\b(?:squash|cola|vand|danskvand|\w*sodavand|ginger|ingefær|tonic|juice|saft|"
    r"cider|radlerjuice|shampoo|shower|balsam|sprit|håndsæbe|deo|sæbe|"
    r"likør|cocktail|vodka|gin|whisk(?:e)?y|eddike|marinade|sirup|sauce|sovs|"
    r"ølglas|vinglas|glas|glasflaske med låg|køletaske|sodamix|koncentrat|"
    r"gaveæske|tilbehør|shandy|protein|tørshampoo|supper|haribo|"
    r"lager haves|på lager|lager rækker)\b"
)
STYLES = (
    (re.compile(r"\b(?:ipa|sipa|dipa|neipa|india[n]? pale ale)\b"), "IPA"),
    (re.compile(r"\bpale ale\b"), "Pale ale"),
    (re.compile(r"\bstout\b"), "Stout"),
    (re.compile(r"\b(?:limfjords)?porter\b"), "Porter"),
    (
        re.compile(
            r"\b(?:hvedeøl|weissbier|weizen(?:bier)?|wheat beer|witbier|weissbr)\b"
        ),
        "Hvedeøl",
    ),
    (re.compile(r"\b(?:jule ?øl|julebryg|christmas (?:beer|ale))\b"), "Juleøl"),
    (re.compile(r"\b(?:pils(?:ner|ener)?|grøn tuborg)\b"), "Pilsner"),
    (re.compile(r"\bclassic\b"), "Classic"),
    (re.compile(r"\blager\b"), "Lager"),
)
FREE = re.compile(
    r"\b(?:alkohol ?fri(?:t|e)?|alko? fri|non alcoholic|alcohol free|"
    r"uden alkohol|alkoholfrei|zero alcohol|nul procent|tuborg nul)\b"
)
ZERO_LABEL = re.compile(r"(?<![\d.,])0[.,]00?\b")
FREE_SHELVES = {"alkoholfrie øl", "alkoholfri øl/vin", "alkoholfri øl & rtd"}
PERCENT = re.compile(r"(?<![\d.,])(\d{1,2}(?:[.,]\d{1,2})?)\s*%")
SPIRIT = re.compile(
    r"\b(vodka|gin|whisk(?:e)?y|rom|rum|tequila|cognac|snaps|akvavit|aquavit|bourbon)\b"
)
REJECT_SPIRIT = re.compile(
    r"\b(?:aroma|sirup|essens|ekstrakt|glas|glass|gaveæske|soda|ginger|"
    r"tonic|lemonade|cola|liqueur|likør|shots?|cocktail|cocktails|mojito|"
    r"daiquiri|margarita|martini|spritz|mixed|drink|drinks|juice|royal club|"
    r"crush|cider|madkasse\w*|opdelt|opbevaring|gløgg|gl gg|vanilla|vanilje|is|flødeis|"
    r"mix|mixer|ice|rtd|te|kaffe|sauce|sovs|marinade|barbecue|bbq|"
    r"sæbe|håndsprit|shampoo|body|parfume|skyllemiddel|rengøring|"
    r"duft|deo|sardiner|rogn|trøffel|rosin|chokolade|sild|fadlagret øl|"
    r"vin|rødvin|hvidvin|\w*øl|ale|stout|\w*porter|bryghus|lager|flere varianter)\b"
)
SPIRIT_STYLE = {
    "rum": "Rom",
    "whiskey": "Whisky",
    "bourbon": "Whisky",
    "akvavit": "Snaps",
    "aquavit": "Snaps",
}
MIXERS = {"rtd", "ready to drink", "sodavand", "mixere u/alkohol", "mejeri & køl"}


def printed_strength(name):
    """Return one printed percentage. Skip savings and percentage ranges."""
    if "%" not in name or re.search(
        r"rabat|spar\s+\d|\d\s*[-–/]\s*\d|%\s*(?:[-–/]|billigere)", name, re.IGNORECASE
    ):
        return None
    amounts = {float(p.replace(",", ".")) for p in PERCENT.findall(name)}
    return amounts.pop() if len(amounts) == 1 else None


def classify_drink(row, text):
    if row.get("kind") or row["unit"] != "ml" or not row["qty"]:
        return
    category = (row.get("category") or "").casefold()
    if category in MIXERS:
        return
    if (
        row["qty"] >= 150
        and (category in BEER_SHELVES or BEER.search(text))
        and not REJECT_BEER.search(text)
    ):
        strength = printed_strength(row["name"])
        if strength is not None and strength > 20:
            return
        marked_free = (
            category in FREE_SHELVES
            or FREE.search(text)
            or ZERO_LABEL.search(row["name"])
            or strength == 0
        )
        low = strength is not None and strength <= 0.5
        # A low number does not itself supply a missing free-from claim.
        if (low and not marked_free) or (
            marked_free and strength is not None and not low
        ):
            return
        style = next((name for pattern, name in STYLES if pattern.search(text)), None)
        if not style and category == "pilsner":
            style = "Pilsner"
        row.update(
            kind="beer-free" if marked_free else "beer", form=style or "Andre øl"
        )
    elif (
        200 <= row["qty"] <= 2000
        and row["qty"] not in {250, 275, 330, 440}
        and (names := SPIRIT.findall(text))
        and not FREE.search(text)
        and not ZERO_LABEL.search(row["name"])
        and not REJECT_SPIRIT.search(text)
        and not row.get("variants")
        and category != "alkoholfri øl & rtd"
    ):
        strength = printed_strength(row["name"])
        if strength is not None and not 15 <= strength <= 80:
            return
        styles = {SPIRIT_STYLE.get(n, n.capitalize()) for n in names}
        if len(styles) != 1:
            return
        row.update(kind="spirits", form=styles.pop())
    else:
        return
    if strength is not None and not row.get("variants"):
        row["abv"] = strength


def check_beer_labels(rows):
    """Keep ambiguous abbreviations out of ordinary beer comparisons.

    Only the category can carry across an unambiguous pack. Each strength
    must be printed on the listing itself, including when a shopper types 0.0.
    """
    beer = [r for r in rows if r.get("kind") in {"beer", "beer-free"}]
    if len(beer) < 2:
        return
    peers = [
        r
        for r in beer
        if len(r["codes"]) == 1
        and not r.get("sizeConflict")
        and not r.get("variants")
        and not r.get("groupOffer")
    ]
    free = [r for r in peers if r["kind"] == "beer-free"]
    if not free or len({r["qty"] for r in peers}) > 1:
        return
    if (
        any(r["kind"] == "beer" and r.get("abv") for r in peers)
        or len({r["abv"] for r in peers if r.get("abv") is not None}) > 1
    ):
        # A conflicting declaration is not safe to use as category evidence.
        for r in peers:
            r.pop("kind", None)
            r.pop("form", None)
            r["strengthConflict"] = True
        return
    for r in peers:
        if r["kind"] == "beer" and any(r["store"] != f["store"] for f in free):
            r.update(kind="beer-free", freeSource="gtin")
