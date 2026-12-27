"""Small, conservative Danish grocery categories. They are search hints, not identity."""

import re

CONCENTRATE = re.compile(r"soda\s*stream|soda mix|sirup|koncentrat|sodavandsmaskine")
# Order matters. For example, "Mango Loco" and "Fiesta Mango" share a fruit.
MONSTER = [
    (r"ultra white|white ultra", "Ultra White"),
    (r"vice guav", "Ultra Vice Guava"),
    (r"ultra (?:energidrik )?rosa\b", "Ultra Rosa"),
    (r"(?:fantasy )?ruby red", "Ultra Fantasy Ruby Red"),
    (r"ultra .*?(?:vandmelon|watermelon)", "Ultra Watermelon"),
    (r"aussie lemonade", "Aussie Lemonade"),
    (r"khaotic", "Khaotic"),
    (r"ultra paradise", "Ultra Paradise"),
    (r"ultra blue", "Ultra Blue"),
    (r"fiesta", "Ultra Fiesta Mango"),
    (r"strawberry dreams|ultra strawberry", "Ultra Strawberry Dreams"),
    (r"peachy keen", "Ultra Peachy Keen"),
    (r"ultra gold", "Ultra Gold"),
    (r"mango loco", "Mango Loco"),
    (r"pipeline", "Pipeline Punch"),
    (r"rio punch", "Rio Punch"),
    (r"monarch", "Monarch"),
    (r"viking berry", "Viking Berry"),
    (r"norris", "Lando Norris"),
    (r"hamilton", "Lewis Hamilton"),
    (r"rossi", "Rossi"),
    (r"full throttle", "Full Throttle"),
    (r"absolutely zero", "Absolutely Zero"),
    (r"monster (?:energy )?original\b", "Original"),
    (r"zero sugar", "Zero Sugar"),
]
PEPSI = [
    (r"lime", "Lime"),
    (r"lemon", "Lemon"),
    (r"mango", "Mango"),
    (r"cherry|kirsebær", "Cherry"),
    (r"strawberr", "Strawberries 'n' Cream"),
    (r"cream soda", "Cream Soda"),
    (r"koffeinfri|caffeine free", "Koffeinfri"),
]


def classify(row, text):
    family = row.get("family", "")
    if "pepsi" in text or "cola" in text:
        if CONCENTRATE.search(text):
            row["kind"] = "concentrate"
            return
        # Some Coop delivery records print the size between Max and Pepsi.
        # Do not treat a "maks. 6 stk." purchase limit as a brand.
        if "pepsi max" in text or (
            row["unit"] == "ml"
            and re.fullmatch(r"max \d+(?: \d+)?\s*(?:ml|cl|l|liter) pepsi", text)
        ):
            row["kind"] = "pepsi-max"
            flavour = next(
                (name for pattern, name in PEPSI if re.search(pattern, text)), None
            )
            row["flavour"] = flavour or (
                "Flere varianter" if row.get("variants") else "Original"
            )
            row["family"] = "pepsi max" + (" " + flavour.lower() if flavour else "")
            if row["unit"] == "ml" and row["qty"] > 12000:
                row.update(unit="", qty=0, sizeConflict=True)
            return
    if (
        re.search(r"\b(?:cola|pepsi)\b", text)
        and row["unit"] == "ml"
        and not re.search(
            "juice|energidrik|rom |sirup|saft|blandet|koncentrat|soda mix|shots|shampoo|likør",
            text,
        )
    ):
        row["kind"] = "cola" if "cola" in text else "pepsi"
        return
    if "monster" in text and (
        family.startswith("monster ultra ")
        or (
            re.search(
                r"^monster\b|\bmonster (?:energy|ultra|energidrik)|\benergidrik\b.*\bmonster\b",
                text,
            )
            and not re.search(r"\b(high|jam|truck|capri|monstera|legetøj)\b", text)
            and (row["unit"] == "ml" or "energidrik" in text or "energy" in text)
        )
    ):
        row["kind"] = "monster"
        if family in {"monster ultra white", "monster ultra vice guava"}:
            row["flavour"] = (
                "Ultra White" if family.endswith("white") else "Ultra Vice Guava"
            )
            return
        for pattern, variant in MONSTER:
            if re.search(pattern, text):
                if "mega" in text:
                    variant += " Mega"
                row["flavour"] = variant
                row["family"] = "monster " + variant.lower()
                return
        # Generic energy-drink descriptions don't establish that this is a
        # particular flavour, even where an importer guesses it from the image.
        row["flavour"] = "Ikke angivet"
        return
    if re.search(
        r"\b(?:hk|hakket) (?:økologisk |øko )?(?:okse|kødkvæg)|\boksefars\b", text
    ) and not re.search(
        r"gris|grønt|svin|kalv|burger|bøffer|kylling|stegeflæsk|koteletter", text
    ):
        row["kind"] = "beef"
        m = re.search(r"\b(?:\d+\s*[-–]\s*)?(\d{1,2})\s*%", row["name"])
        if m:
            row["fatMax"] = int(m[1])
        return
    if "asparges" in text and not re.search(
        r"suppe|høns|tartelet|rejer|salat|kylling", text
    ):
        if (
            re.search(
                r"asparges ?snit(?:ter)?\b|snitte(?:t|de)? (?:hvide )?asparges|asparges i snitter|aspargesstykker",
                text,
            )
            and "hele" not in text
        ):
            row["kind"] = "asparagus-tips"
        elif re.search(
            "hvide asparges|kongeasparges|slikasparges", text
        ) and not re.search(r"frisk|bundt", text):
            row["kind"] = "asparagus"
    if (
        "smør" in text
        and not re.search(
            r"ost|kiks|boller|kartof|hvidløg|chokolade|sauce|sovs|kage|chips|peanut|jordnød|mandel|fisk|kaffe|vanilje|kakao|dressing|blandingsprodukt|smørbar|bagt|flødeis|hår|smørrebrød",
            text,
        )
        and re.search(r"\bsmør\b|mejerismør|kærnet smør", text)
        and row["unit"] != "ml"
    ):
        row["kind"] = "butter"
    if (
        re.search(r"kaffe|espresso|arabica", text)
        and not re.search(
            r"afkalk|kaffecreme|kaffefløde|kaffeewei|drys til kaffe|dadelkaffe|maskine|filterholder|bæger|kaffefilter|sirup|kopper|mælk|fløde|kaffekande|krus|kaffekop|kaffemølle|kaffebord|kage|chokolade|likør|karamel|protein|kaffestel|kiks|kakao|krydder|sukkerknald",
            text,
        )
        and row["unit"] == "g"
    ):
        row["kind"] = "coffee"
        if "instant" in text or "frysetørret" in text:
            row["form"] = "Instant"
        elif "kaps" in text or "nespresso" in text or "pods" in text:
            row["form"] = "Kapsler"
            # Outer cartons and individual capsule boxes share a catalogue name.
            if re.search(r"\b\d+\s*[x×]\s*\d{2,}\s*g\b", row["name"], re.IGNORECASE):
                row.update(unit="", qty=0, sizeConflict=True)
        elif "bønner" in text:
            row["form"] = "Hele bønner"
        elif "formalet" in text or "malet" in text or "filterkaffe" in text:
            row["form"] = "Formalet"
        else:
            row["form"] = "Ikke angivet"


def labelled_count(row):
    """Read an explicit count, excluding any subsequent purchase conditions."""
    # A flyer may say '1,5 liter. Max. 6 stk. pr. kunde'. Only read the
    # pack description before any limit or loyalty terms.
    description = re.split(
        r"(?<!pepsi )\b(?:maks|max)\.?\s+\d|\b(?:ved køb|pr\. kunde|flere end|herefter|derefter|højst)\b",
        row["name"],
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    match = re.search(
        r"\b(\d{1,2})\s*(?:[x×]\s*\d|[- ]?\s*(?:pk|pak|pakke|pack|dåser|flasker)(?:\b|$))",
        description,
        re.IGNORECASE,
    )
    if (
        not match
        and not row.get("groupOffer")
        and row.get("kind") in {"monster", "pepsi-max"}
    ):
        match = re.search(
            r"\b(\d{1,2})\s*stk\.?(?:\s+·|\s*$|\s+[aà]\b)", description, re.IGNORECASE
        )
    return description, (int(match[1]) if match else None)


def pack_size(row):
    """Populate drink counts only if both total and per-piece size are credible."""
    if row.get("pieces") or row["unit"] != "ml" or not row["qty"]:
        return
    description, printed = labelled_count(row)
    count = row.get("packCount") or printed
    if not count or count < 2:
        if not row.get("groupOffer") and (
            (
                row.get("kind") == "pepsi-max"
                and (
                    row["qty"] == 330
                    or (
                        row["qty"] in {500, 1500}
                        and re.search(
                            r"\b(?:[01][.,]50?\s*(?:l|lt|ltr|liter)|1?50\s*cl|1?500\s*ml)\b",
                            description,
                            re.IGNORECASE,
                        )
                    )
                )
                and not re.search(
                    r"\b(?:pak|kasse|multipack|ramme)\b", description, re.IGNORECASE
                )
            )
            or (row.get("kind") == "monster" and row["qty"] == 500)
        ):
            row.update(pieces=1, pieceSize=int(row["qty"]))
        return
    size = row["qty"] / count
    if size < 150 and (
        row.get("kind") in {"monster", "pepsi-max", "beer", "beer-free"}
        or re.search(
            r"\b(?:hi[- ]?cone|pilsner|dåser?|ds)\b", description, re.IGNORECASE
        )
    ):
        # A six-pack labelled 33 cl cannot confirm six 55 ml cans. Withhold
        # this listing's size before count evidence can spread via a GTIN.
        row.update(qty=0, unit="", sizeConflict=True)
    elif size >= 50 and size == int(size):
        row.update(pieces=count, pieceSize=int(size))
