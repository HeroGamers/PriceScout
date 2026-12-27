"""Conservative product and quantity evidence shared by import, queries and scans."""

import json
import re
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from urllib.parse import urlparse

from beverages import check_beer_labels, classify_drink
from classification import classify, labelled_count, pack_size
from softdrinks import BRANDS, soft_drink, supplier_pack
from staples import classify_staple

PACK = re.compile(
    r"(?<![\d.,/])(?:(\d{1,3})\s*[x×]\s*)?(\d+(?:[.,]\d+)?)\s*(kg|gr?|ml|cl|dl|l(?:tr?|iter)?)\b",
    re.IGNORECASE,
)
RANGE = re.compile(
    r"\d[.,\d]*\s*[-–/]\s*\d[.,\d]*\s*(?:kg|gr?|ml|cl|dl|l(?:tr?|iter)?)\b",
    re.IGNORECASE,
)
GTIN_SIZES = (8, 12, 13, 14)
INVALID = (0, "")


def ore(value):
    return int(
        (Decimal(str(value or 0)) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    )


def valid_gtin(code: str) -> bool:
    if (
        not isinstance(code, str)
        or len(code) not in GTIN_SIZES
        or not code.isascii()
        or not code.isdigit()
        or not int(code)
    ):
        return False
    return sum(int(c) * (3 if j % 2 else 1) for j, c in enumerate(code[::-1])) % 10 == 0


def global_code(code):
    """Match only verified, unrestricted GTINs across sellers."""
    if not valid_gtin(code):
        return None
    key = code.zfill(14)
    if key[1:3] in {"02", "04"} or key[1] == "2":
        return None
    return key


def measure(name: str, qty=0, unit=""):
    """Read declared metric pack contents, suppressing ranges and conflicts."""
    # Wine labels sometimes list the country / vintage / volume. A 4-digit
    # vintage in that specific position is not the first half of a size range.
    name = re.sub(
        r"(?<=/)\s*(?:19|20)\d{2}\s*/\s*(?=\d+(?:[.,]\d+)?\s*(?:l|cl)\b)",
        " ",
        name,
        flags=re.IGNORECASE,
    )
    if RANGE.search(name) or re.search(
        r"affaldss[æa]k|frysepose|affalds?pose|aff\.pose|spandepose|opbevaringsboks|\bbleer\b",
        name,
        re.IGNORECASE,
    ):
        return INVALID
    declared = (qty or 0) > 0 and unit in {"g", "ml"}
    sizes = set()
    for m in PACK.finditer(name):
        n, v, u = m.groups()
        u = u.lower()
        dimension = "g" if u in {"g", "gr", "kg"} else "ml"
        factor = {"kg": 1000, "ml": 1, "dl": 100, "cl": 10, "g": 1, "gr": 1}.get(
            u, 1000
        )
        amount = float(Decimal(v.replace(",", ".")) * int(n or 1) * factor)
        sizes.add((amount, dimension))
    if len(sizes) > 1:
        return INVALID
    if sizes:
        amount, dimension = sizes.pop()
        if declared and (dimension != unit or abs(amount - qty) > qty * 0.03):
            return INVALID
        if not declared:
            qty, unit = amount, dimension
    if not qty or unit not in ("ml", "g") or not 1 <= qty <= 25000:
        return INVALID
    if qty < 5 and not re.search(
        r"\b\d+(?:[.,]\d+)?\s*(?:g|ml)\b", name, re.IGNORECASE
    ):
        return INVALID
    return qty, unit


def fold(text):
    return re.sub("[^a-z0-9æøå]+", " ", text.casefold()).strip()


def dagrofa_size(name, qty, unit):
    """Withhold implausible units shared by Dagrofa shelves and feeds.

    The value sometimes denotes pieces, cl or litres even when the field
    says g or ml. Never pick a conversion factor. A verified GTIN with a
    single compatible amount elsewhere can still supply the missing size.
    """
    if not qty:
        return INVALID
    text = name.casefold()
    if unit == "ml":
        if qty < 100 and (
            qty % 1
            or re.search(
                r"\b(?:monster|red bull|faxe kondi|fun light|ice tea|iste|pepsi|cola|kildevand|nektar)\b"
                r"|(?:juice|saft|juleøl)\b",
                text,
            )
            and not re.search(r"shot|essens|ekstrakt|aroma", text)
        ):
            return INVALID
        if qty > 3000 and re.search(r"vitamin daily|sun lolly|rynkeby tørst", text):
            return INVALID
    if unit == "g" and (
        "kaffefilter" in text
        or (
            qty in {198, 396, 594, 792}
            and re.search(r"\b(?:julebryg|pilsner|tuborg|heineken|carlsberg)\b", text)
            and re.search(r"\b\d+[- ]?p(?:a)?k\b", text)
        )
        or qty <= 10
        and re.search(r"\b(?:sbux|starbucks|æbl|æbler)\b", text)
    ):
        return INVALID
    return qty, unit


# Distinct trade items for each package. Each unit contains a verified 500 ml can.
MONSTER_WHITE = {
    "5060337502290": 1,
    "5060751218142": 4,
    "5060947547568": 8,
}
# Nemlig identifies the packs by description rather than by a public GTIN.
NAMED_PACKS = {"nemlig-5056414": 4, "nemlig-5064907": 1, "nemlig-5071552": 8}
DRINK_LABELS = {
    code.zfill(14): info
    for code, info in json.loads(
        (
            Path(__file__).resolve().parents[1] / "shared/dk-drink-labels.json"
        ).read_bytes()
    ).items()
}
PANT_RATES = {"A": 100, "B": 150, "C": 300}
SALLING_PACKS = json.loads(
    (Path(__file__).resolve().parents[1] / "shared/dk-salling-packs.json").read_bytes()
)


def salling_pack(row, count, ml):
    """A reviewed product photo must still belong to this seller SKU and barcode."""
    host = {"fotex": "www.foetex.dk", "bilkatogo": "www.bilkatogo.dk"}.get(row["store"])
    if not host or len(row["codes"]) != 1:
        return None
    entry = SALLING_PACKS.get(row["codes"][0])
    if not entry or row.get("image") != entry["source"]:
        return None
    link = urlparse(row.get("link") or "")
    if (
        link.scheme == "https"
        and link.netloc == host
        and link.path.rstrip("/").endswith("/" + entry["sku"])
        and count == entry["count"]
        and ml == entry["ml"]
        and (not row.get("container") or entry.get("container") == row["container"])
    ):
        return entry
    return None


def drink_label(row):
    """Only apply a reviewed Danish label to that complete trade item.

    Never override the fee quoted by a shop. A conflicting fee on an
    inclusive platform is useful locally but cannot price another store.
    """
    supplier_pack(row)
    if not row.get("pieces") or row["unit"] != "ml" or row.get("sizeConflict"):
        return
    pack = salling_pack(row, row["pieces"], row["pieceSize"])
    if pack and row["qty"] == pack["count"] * pack["ml"]:
        if pack.get("container"):
            row.update(container=pack["container"], containerSource="sku-photo")
        if pack.get("crate"):
            row["crate"] = True
        if pack.get("pant") and row.get("deposit") is None:
            row.update(
                deposit=PANT_RATES[pack["pant"]] * pack["count"],
                depositSource="pant-rate",
            )
    label = (
        DRINK_LABELS.get(row["codes"][0].zfill(14)) if len(row["codes"]) == 1 else None
    )
    if (
        label
        and all(
            row.get(field) == label[field]
            for field in ("family", "pieces", "pieceSize")
        )
        and row["qty"] == label["pieces"] * label["pieceSize"]
    ):
        if row.get("container") and row["container"] != label["container"]:
            return
        if not row.get("container"):
            row.update(container=label["container"], containerSource="label-gtin")
        expected = PANT_RATES[label["pant"]] * row["pieces"]
        if row.get("deposit") is None and row.get("source") != "wolt":
            row.update(deposit=expected, depositSource="pant-rate")
    elif (
        row.get("packLabels") and row["container"] == "can" and row["pieceSize"] < 1000
    ):
        expected = PANT_RATES["A"] * row["pieces"]
        if row.get("deposit") is None and row.get("source") != "wolt":
            row.update(deposit=expected, depositSource="pant-rate")
    elif (
        row.get("container") == "bottle"
        and row["pieceSize"] < 1000
        and re.search(r"\bPET\b", row["name"], re.IGNORECASE)
    ):
        expected = PANT_RATES["B"] * row["pieces"]
    else:
        return
    if row.get("deposit") and row["deposit"] != expected:
        row["expectedDeposit"] = expected


def screen_codes(row):
    codes = list(dict.fromkeys(c for c in row["codes"] if valid_gtin(c)))
    row["codes"] = codes
    restricted = [c for c in codes if not global_code(c)]
    if restricted:
        row["localCodes"] = restricted
    # BilkaToGo and 7-Eleven both specify caffeine for this exact GTIN.
    # Retain the retailer's label as a warning when a feed disagrees.
    if "00000057095967" in {c.zfill(14) for c in codes} and re.search(
        r"\b(?:koffein[- ]?fri|uden koffein|caffeine[- ]?free)\b",
        row["name"],
        re.IGNORECASE,
    ):
        row["variantConflict"] = "caffeine"


DRAINED_WEIGHTS = {
    code.zfill(14): evidence
    for code, evidence in json.loads(
        (
            Path(__file__).resolve().parents[1] / "shared/dk-drained-weights.json"
        ).read_bytes()
    ).items()
}


def canned_weight(row):
    """Keep the amount including liquid separate from the drained weight."""
    if row.get("sizeConflict") or row["unit"] not in {"g", ""}:
        return
    key = row["codes"][0].zfill(14) if len(row["codes"]) == 1 else None
    reviewed = DRAINED_WEIGHTS.get(key)
    declared = row.get("declaredWeights")
    if not reviewed and not declared and key != "07311041075838":
        return
    name = row["name"].casefold()
    if (
        key == "07311041075838"
        and "asparges" in name
        and not declared
        and row["qty"] in {0, 430}
    ):
        # The First Price listing gives only the 430 g amount. It cannot
        # establish the amount of asparagus inside the can.
        row.update(totalWeightG=430, qty=0, unit="", weightBasis="unknown")
        return
    if reviewed and reviewed["label"] not in name:
        return
    evidence = declared or reviewed
    if not evidence or row["unit"] != "g" or not row["qty"]:
        return
    total, drained = evidence["total"], evidence["drained"]
    # A previous pack size can remain in the title even after the structured
    # fields change. Do not silently replace such a 225/570 label with 230/600.
    pair = re.search(r"\b(\d{2,4})\s*(?:g\s*)?/\s*(\d{2,4})(?:\s*g)?\b", name)
    if (
        row["qty"] not in {total, drained}
        or not 0 < drained < total
        or pair
        and {int(pair[1]), int(pair[2])} != {total, drained}
        or reviewed
        and (total, drained) != (reviewed["total"], reviewed["drained"])
        or row.get("totalWeightG", total) != total
    ):
        row.update(qty=0, unit="", sizeConflict=True)
        return
    row.update(
        totalWeightG=total,
        qty=drained,
        weightBasis="drained",
        sizeSource="label" if declared else "label-gtin",
    )


def specific_family(row):
    text = fold(row["name"])
    white = next((MONSTER_WHITE[c] for c in row["codes"] if c in MONSTER_WHITE), None)
    if not white and "ultra white" in text and "dåse" in text:
        white = NAMED_PACKS.get(row["id"])
    if white and row["qty"] == white * 500 and row["unit"] == "ml":
        row.update(
            family="monster ultra white",
            pieces=white,
            pieceSize=500,
            deposit=row["deposit"] if row.get("deposit") is not None else white * 100,
            aliases="Monster Ultra White Hvid Monster",
        )
        return
    if (
        "monster" in text
        and ("guava" in text or "guave" in text)
        and ("vice" in text or "5056784919958" in row["codes"])
    ):
        row.update(
            family="monster ultra vice guava", aliases="Monster Ultra Vice Guava"
        )
        return


# Public product descriptions for these three bottles are linked in research/README.md.
# A reviewed size alone never replaces a measurement. Also require matching stock
# on the same GTIN, the exact observed 10x discrepancy and the single bottle deposit.
REVIEWED_BOTTLES = {
    "03301591001238": 750,  # Aarstiderne Æble-/Hindbærbrus
    "03301591001245": 750,  # Aarstiderne Æble-/Blåbærbrus
    "05712495006126": 500,  # Teedawn Wheat Dreams
}
WOLT_DRINKS = {
    "Sodavand",
    "Energi & sport",
    "Energidrikke",
    "Vand & sodavand",
    "Frisk & let",
    "Alkoholfri øl",
    "Alkoholfri øl & RTD",
    "Pilsner",
    "Lager & Classic",
    "IPA & Pale Ale",
    "Øl & RTD",
    "🧊Kolde Dåser & Vand",
    "⚡Energi & Booster",
    "🥤Sodavand (0,5L)",
    "🥤De Store Favoritter (1.5L - 2L)",
}


def volume_basis(row):
    """Keep the yield after dilution separate from the liquid in the bottle."""
    deposit = row.get("deposit") or 0
    q, u = row["qty"], row["unit"]
    if (
        row.get("source") == "wolt"
        and row.get("category") in WOLT_DRINKS
        and not row.get("sizeConflict")
        and not row.get("reportedMeasure")
        and deposit
        and q
        and (
            u == "g"
            or (
                u == "ml"
                and (q > 3000 and deposit < 300 or q <= 500 and deposit >= 400)
            )
        )
    ):
        # Some partner listings give kg prices for drinks, or a single can's
        # volume on an entire carton. Isolate that value before GTIN grouping.
        row.update(
            reportedMeasure={"qty": q, "unit": u}, qty=0, unit="", sizeConflict=True
        )
        return
    if row["unit"] != "ml":
        return
    name = row["name"]
    if (
        row["store"] in {"fotex", "bilkatogo", "netto"}
        and row["qty"] >= 2500
        and re.search(
            r"\b(?:l|ltr|liter)\.?\s+blandet\b|\btil opbla(?:nd|dn)|\bsodastream\b.*soda mix",
            name,
            re.IGNORECASE,
        )
        and not re.search(
            r"\d\s*[x×]\s*\d|\b\d+[- ]?(?:pk|pak|stk)\b", name, re.IGNORECASE
        )
    ):
        row.update(preparedMl=row["qty"], qty=0, unit="", kind="concentrate")
    elif (
        row.get("source") == "wolt"
        and row.get("category") in {"Juice", "Saft", "Sodavand", "Energi & sport"}
        and row["qty"] < 10
    ):
        # A partner's public shelf can say 2 ml for a whole juice carton.
        row.update(qty=0, unit="")


def confirm_wolt_volume(rows):
    """Use a separately declared volume. Never convert a weight using density."""
    pending = [r for r in rows if r.get("reportedMeasure") and r.get("sizeConflict")]
    if not pending:
        return
    evidence = [
        r
        for r in rows
        if r["qty"]
        and len(r["codes"]) == 1
        and not r.get("groupOffer")
        and not r.get("sizeConflict")
        and not r.get("reportedMeasure")
        and r.get("sizeSource") in (None, "label")
    ]
    sizes = {(r["qty"], r["unit"]) for r in evidence}
    if len(sizes) != 1:
        return
    total, unit = next(iter(sizes))
    if unit != "ml":
        return
    counts = {(r["pieces"], r["pieceSize"]) for r in evidence if r.get("pieces")}
    if len(counts) > 1:
        return
    for row in pending:
        if (
            len(row["codes"]) != 1
            or row.get("groupOffer")
            or not any(r["store"] != row["store"] for r in evidence)
        ):
            continue
        original = row["reportedMeasure"]
        q = original["qty"]
        deposit = row["deposit"]
        _, printed = labelled_count(row)
        if printed and counts and printed != next(iter(counts))[0]:
            continue
        if original["unit"] == "g":
            if q != total:
                continue
        elif q > 3000:
            if (
                REVIEWED_BOTTLES.get(row["codes"][0].zfill(14)) != total
                or q != 10 * total
                or deposit != 100
                or printed
            ):
                continue
        else:
            if not counts:
                continue
            count, size = next(iter(counts))
            if not (
                2 <= count <= 48
                and q == size
                and count * size == total
                and deposit == count * 100
                and any(
                    r["store"] != row["store"] and r.get("pieces") == count
                    for r in evidence
                )
            ):
                continue
        row.pop("sizeConflict")
        row.update(qty=total, unit="ml", sizeSource="volume-gtin")
        categories(row)


def confirm_rate_pack(rows):
    """A seller's rate alone cannot distinguish a carton from a bad unit field."""
    if not any(r.get("ratePack") for r in rows):
        return
    sizes = {
        (r["qty"], r["unit"])
        for r in rows
        if r["qty"]
        and len(r["codes"]) == 1
        and not any(
            r.get(key)
            for key in (
                "ratePack",
                "groupOffer",
                "sizeSource",
                "sizeConflict",
                "weightBasis",
            )
        )
    }
    for row in rows:
        pack = row.get("ratePack")
        if (
            not pack
            or len(row["codes"]) != 1
            or row["qty"]
            or not row.get("sizeConflict")
        ):
            continue
        count, size, unit = pack["count"], pack["size"], pack["unit"]
        total = count * size
        label = DRINK_LABELS.get(row["codes"][0].zfill(14))
        pictured = unit == "ml" and salling_pack(row, count, size)
        if sizes and sizes != {(total, unit)}:
            continue
        if (
            not sizes
            and not pictured
            and not (
                label
                and unit == "ml"
                and label["pieces"] == count
                and label["pieceSize"] == size
                and row.get("family") == label["family"]
            )
        ):
            continue
        row.pop("sizeConflict")
        row.pop("ratePack")
        row.update(
            qty=total,
            unit=unit,
            packCount=count,
            packSource="photo-rate" if pictured else "gtin-rate",
            sizeSource="pack-gtin",
        )
        row["reportedUnitMl" if unit == "ml" else "reportedUnitG"] = size
        categories(row)


def confirm_carton(rows):
    """Require the same GTIN, an explicit outside count and the reported total."""
    if not any(r.get("reportedPackMl") for r in rows):
        return
    evidence = {
        (r["pieces"], r["pieceSize"])
        for r in rows
        if r.get("pieces", 0) > 1
        and len(r["codes"]) == 1
        and not r.get("sizeConflict")
        and not r.get("sizeSource")
        and not r.get("groupOffer")
        and r["unit"] == "ml"
        and r["qty"] == r["pieces"] * r["pieceSize"]
        and 100 <= r["pieceSize"] <= 2000
        and r["store"] not in {"fotex", "bilkatogo"}
    }
    if len(evidence) != 1:
        return
    n, ml = next(iter(evidence))
    if any(
        (r["qty"] and (r["qty"], r["unit"]) != (n * ml, "ml"))
        or (r.get("sizeConflict") and r.get("reportedPackMl") != n * ml)
        for r in rows
    ):
        return
    for row in rows:
        if (
            row.get("reportedPackMl") != n * ml
            or not row.get("sizeConflict")
            or row.get("codeSource") != "madpris-sku"
            or len(row["codes"]) != 1
        ):
            continue
        labelled, unit = measure(row["name"])
        # Some labels contain a fraction of a litre followed by "cl".
        # Accept that typo only if both other sources agree and the label
        # explicitly specifies the same count and numeric amount in litres.
        fraction = re.search(
            r"\b(\d{1,2})\s*[x×]\s*(0[.,]\d+)\s*cl\b", row["name"], re.IGNORECASE
        )
        if (labelled, unit) != (ml, "ml") and not (
            fraction
            and int(fraction[1]) == n
            and Decimal(fraction[2].replace(",", ".")) * 1000 == ml
        ):
            continue
        row.pop("sizeConflict")
        row.update(
            qty=n * ml,
            unit="ml",
            pieces=n,
            pieceSize=ml,
            sizeSource="pack-gtin",
            reportedUnitMl=ml,
        )
        categories(row)


def merchandise_key(row):
    # Candidate labels only. Never feed these into exact basket substitutions.
    name = row["name"]
    if row.get("groupOffer") or row.get("flyer"):
        return ""
    if row["store"] in {"fotex", "netto", "bilkatogo"}:
        parts = name.split(" · ")
        name = " ".join(dict.fromkeys(parts))
    elif row["store"] in {"nemlig", "rema1000"}:
        name = name.replace(" · ", " / ").split(" / ")
        name = name[-1] + " " + name[0] if len(name) > 2 else name[0]
    name = PACK.sub(" ", name)
    name = re.sub(
        r"\b\d+\s*[- ]?\s*(?:stk|pak|pk|styk|dåser)\b", " ", name, flags=re.IGNORECASE
    )
    name = fold(name)
    words = set(name.split()) - {
        "dåse",
        "pet",
        "flaske",
        "stk",
        "pak",
        "fl",
        "pk",
        "ex",
        "pant",
        "cl",
        "flasker",
    }
    if not words or sum(len(s) for s in words) < 5:
        return ""
    return " ".join(sorted(words))


def reconcile_drinks(rows):
    """Some retailer records report one can's volume on a multipack GTIN."""
    if not rows or rows[0].get("kind") not in {"monster", "pepsi-max"}:
        return
    for row in rows:
        if row.get("kind") != rows[0]["kind"] or row["unit"] != "ml":
            return
    packs = {
        (r["pieces"], r["pieceSize"])
        for r in rows
        if r.get("pieces", 0) > 1
        and not r.get("sizeConflict")
        and not r.get("groupOffer")
        and len(r["codes"]) == 1
    }
    if (
        len(packs) != 1
        or len({r.get("family") for r in rows}) != 1
        or not rows[0].get("family")
    ):
        return
    pieces, ml = next(iter(packs))
    if any(r["qty"] not in (ml, ml * pieces) for r in rows):
        return
    for r in rows:
        if (
            r["qty"] == ml
            and len(r["codes"]) == 1
            and r.get("codeSource") == "madpris-sku"
            and r.get("source") == "madpris"
            and any(
                other["store"] != r["store"] and other.get("pieces") == pieces
                for other in rows
            )
        ):
            r.update(
                qty=pieces * ml,
                pieces=pieces,
                pieceSize=ml,
                sizeSource="pack-gtin",
                reportedUnitMl=ml,
            )


def categories(row):
    specific_family(row)
    text = fold(row["name"].replace("á", "a"))
    classify(row, text)
    classify_staple(row, text)
    classify_drink(row, text)
    pack_size(row)
    soft_drink(row, text)
    if row["unit"] == "ml" and row.get("kind") in {
        "monster",
        "pepsi-max",
        "pepsi",
        "cola",
        "beer",
        "beer-free",
        "energy",
        *BRANDS,
    }:
        can = bool(re.search(r"\b(?:dåser?|ds|dåseøl|cans?)\b", text))
        bottle = bool(
            re.search(r"\b(?:flasker?|glasflasker?|plastflasker?|pet|bottles?)\b", text)
        )
        if can != bottle:
            row["container"] = "can" if can else "bottle"


def enrich(items):
    labels = defaultdict(list)
    by_code = defaultdict(list)
    for row in items:
        # Keep spelling alternatives searchable without folding unrelated Danish names.
        if re.search(r"\br(?:å|aa?)stoff\b", row["name"], re.IGNORECASE):
            aliases = (row.get("aliases") or "").split()
            row["aliases"] = " ".join(
                dict.fromkeys([*aliases, "Råstoff", "Raastoff", "Rastoff"])
            )
        screen_codes(row)
        canned_weight(row)
        volume_basis(row)
        # Salling's litre field can round a can or bottle to the nearest 10 ml.
        # Prefer the exact printed amount only for that known discrepancy.
        if (
            row["store"] in {"fotex", "bilkatogo", "netto"}
            and row["unit"] == "ml"
            and row["qty"] in {270, 280, 350, 360, 470, 570}
            and re.search(
                r"\b(?:monster|red bull|energidrik|faxe kondi|pepsi|cola|breezer|royal classic)\b",
                row["name"],
                re.IGNORECASE,
            )
        ):
            labelled, unit = measure(row["name"])
            if (
                unit == "ml"
                and labelled in {275, 355, 473, 568}
                and abs(labelled - row["qty"]) <= 5
            ):
                row.update(qty=labelled, sizeSource="label")
        for code in row["codes"]:
            if not row.get("variantConflict") and (key := global_code(code)):
                by_code[key].append(row)
        if row.get("flyer") or row["store"] in {
            "brugsen",
            "kvickly",
            "superbrugsen",
            "365discount",
            "abc",
            "letkob",
        }:
            row["groupOffer"] = True
        name = row["name"]
        if row.get("groupOffer"):
            if re.search(
                r"medlemspris|kun for medlemmer|medlems[ -]?tilbud|plus-pris",
                name,
                re.IGNORECASE,
            ):
                row["member"] = True
            if re.search(r"flere varianter|\beller\b", name, re.IGNORECASE):
                row["variants"] = True
        categories(row)
        if not row.get("family") and row["qty"] and (key := merchandise_key(row)):
            labels[key].append(row)
    for key, rows in labels.items():
        if len(rows) > 1 and len(rows) < 100:
            for row in rows:
                row["family"] = key
    for rows in by_code.values():
        confirm_wolt_volume(rows)
        confirm_rate_pack(rows)
        confirm_carton(rows)
        reconcile_drinks(rows)
        sizes = {(r["qty"], r["unit"]) for r in rows if r["qty"]}
        if len(sizes) > 1:
            for row in rows:
                row["sizeConflict"] = True
        elif len(sizes) == 1:
            for row in rows:
                if (
                    not row["qty"]
                    and len(row["codes"]) == 1
                    and not row.get("sizeConflict")
                    and not row.get("weightBasis")
                    and (
                        not row.get("preparedMl")
                        or all(u == "ml" and q < row["preparedMl"] for q, u in sizes)
                    )
                ):
                    row["qty"], row["unit"] = next(iter(sizes))
                    row["sizeSource"] = "gtin"
                    if row["unit"] == "g":
                        canned_weight(row)
                    # Several search categories require a credible amount.
                    # Re-evaluate the seller label with the recovered unit,
                    # without copying another retailer's brand or category.
                    categories(row)
            counts = {(r["pieces"], r["pieceSize"]) for r in rows if r.get("pieces")}
            for row in rows:
                if (
                    len(counts) == 1
                    and not row.get("pieces")
                    and len(row["codes"]) == 1
                    and row.get("qty")
                ):
                    row["pieces"], row["pieceSize"] = next(iter(counts))
                    if row.get("kind") in BRANDS:
                        soft_drink(row, fold(row["name"]))
                drink_label(row)
            deposits = {
                r["deposit"]
                for r in rows
                if r.get("deposit") is not None
                and not r.get("expectedDeposit")
                and not r.get("sizeConflict")
                and len(r["codes"]) == 1
            }
            # A row missing its size can be the only one naming the can or
            # bottle. Read this evidence after size recovery, in both orders.
            containers = {
                r["container"]
                for r in rows
                if r.get("container")
                and not r.get("sizeConflict")
                and len(r["codes"]) == 1
            }
            for row in rows:
                if (
                    len(containers) == 1
                    and not row.get("container")
                    and row.get("qty")
                    and not row.get("sizeConflict")
                    and len(row["codes"]) == 1
                ):
                    row.update(container=next(iter(containers)), containerSource="gtin")
                if (
                    len(deposits) == 1
                    and 0 not in deposits
                    and len(containers) <= 1
                    and row.get("deposit") is None
                    and not row.get("sizeConflict")
                    and len(row["codes"]) == 1
                ):
                    row["deposit"] = next(iter(deposits))
                    row["depositSource"] = "gtin"
        check_beer_labels(rows)
