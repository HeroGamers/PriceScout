"""Recognise Danish drinks for browsing and exact-count comparisons.

A category can include many flavours. Only a narrowly recognised label may
enter a single-flavour pack calculation. It never grants a barcode match.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

SHARED = Path(__file__).resolve().parents[1] / "shared"
RULES = json.loads((SHARED / "dk-softdrinks.json").read_bytes())
BRANDS = RULES["brands"]
CANDIDATES = {None, "cola", "energy", *BRANDS}
BRAND = re.compile(r"\b(coca ?cola|coke|red ?bull|faxe ?kondi)\b")
ENERGY = re.compile(r"\b(?:energi ?drikk?e?|energy drinks?)\b")
EXCLUDE = re.compile(
    r"\b(?:slik|is|isbar|bolcher|tyggegummi|slush|slushice|slushie|saft|saftevand|sirup|"
    r"rom|rum|whisk(?:ey|y)|vodka|bacardi|jack daniel\w*|likør|cocktail|shots?|krus|suppe|"
    r"maskine|sodastream|soda mix|koncentrat|ekstrakt|glasrens|shampoo|parfume|skrub|kage)\b"
)
SUGAR_FREE = re.compile(
    r"\b(?:sukkerfri(?:t|e)?|sugar ?free|uden sukker|zero(?: sugar)?|0 (?:kcal|kal(?:orie|orier)?))\b"
)
ZERO_KONDI = re.compile(
    r"\bfaxe ?kondi 0 (?:\d{1,2} ?x(?=\d|\b)|(?:\d{1,2} ?pak|dåse|ds|pet)\b)"
)
# Unrecognised words (e.g. a seasonal flavour) must not default to Original.
PACK_WORDS = frozenset(
    [
        "ml",
        "cl",
        "dl",
        "lt",
        "l",
        "ltr",
        "liter",
        "pk",
        "pak",
        "pakke",
        "pack",
        "stk",
        "st",
        "flasker",
        "flaske",
        "fl",
        "a",
        "x",
        "pet",
        "nrpet",
        "plastflaske",
        "glas",
        "glasflaske",
        "glasflasker",
        "ds",
        "cans",
        "can",
        "dåser",
        "dåse",
        "ramme",
        "kasse",
        "sleek",
        "emb",
        "ex",
        "ekskl",
        "pant",
        "indh",
        "sødestoffer",
        "sodavand",
        "sportssodavand",
        "energidrik",
        "energi",
        "drik",
        "energy",
        "drink",
        "original",
        "org",
        "pr",
        "på",
    ]
)
COKE_WORDS = PACK_WORDS | {
    "coca",
    "cola",
    "cocacola",
    "coke",
    "taste",
    "classic",
    "zero",
    "sugar",
    "lime",
    "koffeinfri",
}
KONDI_WORDS = PACK_WORDS | {
    "faxe",
    "kondi",
    "faxekondi",
    "booster",
    "kalorier",
    "kalorie",
    "kal",
    "kcal",
    "sukkerfri",
    "free",
    "sugarfree",
    "zero",
    "lemonade",
    "pink",
    "eksotisk",
    "appelsin",
}
BULL_WORDS = PACK_WORDS | {
    "red",
    "bull",
    "redbull",
    "free",
    "sugar",
    "sugarfree",
    "sukkerfri",
    "sugerfree",
    "zero",
}


def alias(row, text):
    current = row.get("aliases", "")
    if text.casefold() not in current.casefold():
        row["aliases"] = (current + " " + text).strip()


def name_drink(row, variant):
    kind = row["kind"]
    brand = "Monster" if kind == "monster" else BRANDS[kind]["name"]
    display = brand + " " + variant
    family = display.lower().replace("-", " ")
    row.update(drinkName=display, flavour=variant, family=family)
    # Search indexes the variant separately. Don't leave a provisional
    # "Original" alias behind when a barcode identifies a different flavour.
    alias(row, brand)


@dataclass(frozen=True)
class Pack:
    kind: str
    flavour: str
    count: int
    ml: int
    container: str


def supplier_codes():
    """Only consumer GTINs. A case or pallet's logistics code is unrelated."""
    result = {}
    for book in json.loads((SHARED / "dk-supplier-packs.json").read_bytes()):
        for group in book["types"]:
            page = group["page"]
            ref = {"source": book["source"], "url": f"{book['url']}#page={page}"}
            for variant, labels in group["labels"].items():
                for code, count in labels.items():
                    key = code.zfill(14)
                    if key in result:
                        raise ValueError(f"Duplicate supplier GTIN {key}")
                    result[key] = (
                        Pack(
                            group["kind"],
                            variant,
                            count,
                            group["ml"],
                            group["container"],
                        ),
                        ref,
                    )
    return result


SUPPLIER = supplier_codes()


def supplier_pack(row):
    """Check packaging after reconciling total sizes across stores.

    An old and a current barcode can share one retail listing. Require all
    its codes to identify the same pack and keep the shop's own wording.
    """
    if (
        row.get("kind") not in {"coca-cola", "monster"}
        or not row["codes"]
        or row["unit"] != "ml"
        or any(
            row.get(k)
            for k in (
                "sizeConflict",
                "variantConflict",
                "strengthConflict",
                "groupOffer",
                "variants",
                "machineRead",
                "fromPrice",
                "variableWeight",
            )
        )
    ):
        return
    entries = [SUPPLIER.get(c.zfill(14)) for c in row["codes"]]
    if any(entry is None for entry in entries):
        return
    packs = {entry[0] for entry in entries if entry}
    if len(packs) != 1:
        return
    pack = packs.pop()
    if (
        pack.kind != row["kind"]
        or pack.ml * pack.count != row["qty"]
        or row.get("pieces", pack.count) != pack.count
        or row.get("packCount", pack.count) != pack.count
        or row.get("pieceSize", pack.ml) != pack.ml
        or row.get("container", pack.container) != pack.container
    ):
        return
    text = row["name"].casefold()
    actual = (row.get("flavour") or "").removesuffix(" Mega")
    if pack.kind == "monster":
        if not re.search(r"\bmonster\b", text) or not actual:
            return
        if actual == "Ikke angivet":
            # Only resolve a generic label to Original. A new named edition
            # with this code deserves a review before it is interchangeable.
            if pack.flavour == "Original" and not set(
                re.findall(r"[a-zæøå]+", text)
            ) <= PACK_WORDS | {"monster", "mega"}:
                return
        elif actual != pack.flavour:
            return
        if pack.ml == 568:
            alias(row, "Mega")
    # A bare "Coca Cola" is sometimes shorthand for a Zero. Never
    # disregard an explicit variant, e.g. Original, Lime or caffeine-free.
    elif not actual:
        return
    elif actual != pack.flavour:
        generic = actual == "Original" and not re.search(
            r"\b(?:original|classic|org|taste)\b", text
        )
        if not (generic or (actual == "Zero" and pack.flavour.startswith("Zero "))):
            row["variantConflict"] = "supplier"
            return
    name_drink(row, pack.flavour)
    if (
        "Zero" in pack.flavour
        or pack.flavour.startswith("Ultra ")
        or pack.flavour == "Lando Norris"
    ):
        alias(row, "sukkerfri")
    row.update(pieces=pack.count, pieceSize=pack.ml)
    if not row.get("container"):
        row.update(container=pack.container, containerSource="supplier")
    row["packLabels"] = [entry[1] for entry in entries if entry]


def flavour(kind, text, words, free):
    if kind == "coca-cola":
        if not words <= COKE_WORDS:
            return None
        if "zero" in words:
            if "koffeinfri" in words:
                return "Zero Koffeinfri"
            return "Zero Lime" if "lime" in words else "Zero"
        return None if words & {"lime", "koffeinfri", "sugar"} else "Original"
    if kind == "red-bull":
        if not words <= BULL_WORDS:
            return None
        if "zero" in words:
            return "Zero"
        return "Sugarfree" if free else "Original"
    if not words <= KONDI_WORDS:
        return None
    if kind == "booster":
        if words & {"pink", "lemonade", "eksotisk", "appelsin"}:
            return None
        return "Free" if free else "Original"
    if "pink" in words and "lemonade" not in words:
        return None
    variant = next(
        (
            name
            for name in ("Pink Lemonade", "Lemonade", "Appelsin", "Eksotisk")
            if name.lower() in text
        ),
        "",
    )
    return (variant + (" 0 kalorier" if free else "")).strip() or "Original"


def soft_drink(row, text):
    initial = row.get("kind")
    if (
        initial in {"pepsi-max", "pepsi", "monster", "cola"}
        and (initial == "pepsi-max" or SUGAR_FREE.search(text))
        and not row.get("variants")
    ):
        alias(row, "sukkerfri")
    if initial not in CANDIDATES:
        return
    drink = BRAND.search(text)
    if not drink and not ENERGY.search(text):
        return
    if row["unit"] not in {"ml", ""} or EXCLUDE.search(text):
        return
    if not drink:
        if row["unit"] == "ml" and row["qty"] >= 150 and not row.get("groupOffer"):
            row["kind"] = "energy"
            if SUGAR_FREE.search(text):
                alias(row, "sukkerfri")
        return
    brand = drink[1].replace(" ", "")
    if brand in {"cocacola", "coke"}:
        kind = "coca-cola"
    elif brand == "redbull":
        kind = "red-bull"
    elif "booster" in text:
        kind = "booster"
    elif re.search(r"\bfaxe ?kondi pro\b", text):
        return
    else:
        kind = "faxe-kondi"
    product = BRANDS[kind]
    row["kind"] = kind
    alias(row, product["name"])
    if row.get("groupOffer") or row.get("variants") or row.get("variantConflict"):
        return
    words = {w for w in re.findall(r"[a-zæøå]+", text)}
    free = bool(
        SUGAR_FREE.search(text)
        or "sugerfree" in words
        or (
            kind in {"faxe-kondi", "booster"}
            and ("free" in words or ZERO_KONDI.search(text))
        )
    )
    if free:
        alias(row, "sukkerfri")
    size = row.get("pieceSize") or row["qty"]
    if (
        row.get("sizeConflict")
        or row["unit"] != "ml"
        or size not in product["volumes"]
        or row.get("machineRead")
    ):
        return
    if not (variant := flavour(kind, text, words, free)):
        return
    # A drink with one of these sizes can also be the reported volume of
    # a single unit on a carton. An unresolved carton cannot supply a count.
    if not row.get("pieces"):
        if (row.get("deposit") or 0) > 300 or re.search(
            r"\b(?:pak|pack|pk|pakke|kasse|ramme|multipack|dåser|flasker|stk)\b|\d\s*[x×]\s*\d",
            text,
        ):
            return
        row.update(pieces=1, pieceSize=int(size))
    name_drink(row, variant)
