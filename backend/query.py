"""English and Danish grocery searches shared by REST, meal planning and basket quotes."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from products import fold
from softdrinks import BRANDS, RULES
from spelling import unaccent, vocabulary

STAPLES: dict[str, list[str]] = json.loads(
    (Path(__file__).resolve().parents[1] / "shared/dk-staples.json").read_bytes()
)
DRINKS = json.loads(
    (Path(__file__).resolve().parents[1] / "shared/dk-beverages.json").read_bytes()
)
TERMS = vocabulary([*STAPLES, *DRINKS])
ORGANIC = re.compile(r"\bøko(?:logisk[et]?)?\b")
ONION_VARIETY = re.compile(r"forårsløg|skalotte|salatløg|røde? ?løg|løg røde?\b")


def staple(q):
    plain = " ".join(ORGANIC.sub("", q).split())
    if plain not in STAPLES:
        return None
    kind, term = STAPLES[plain]
    return kind, ("øko " + term).strip() if q != plain else term


SIZE = re.compile(
    r"(?:^|\s)(?:(\d{1,2})\s*[x×]\s*)?(\d+(?:[.,]\d+)?)\s*(kg|gr?|ml|cl|dl|l(?:tr?|iter)?)\b"
)
PACK = re.compile(
    r"(?:^|\s)(\d{1,2})\s*[- ]?\s*(?:pack|pakke|pak|pk|dåser|flasker|cans?|bottles?|stk)\b"
)
DRINK_COUNT = re.compile(
    r"^(\d{1,2})\s*(?:[x×]\s*)?(?=(?:(?:hvid|white) )?monster\b|pepsi ?max\b|coca[- ]?cola\b|coke\b|red ?bull\b|faxe ?kondi\b)"
)
BEEF = re.compile(r"hakket (øko\S* )?okse(?:kød)?|oksefars|\b(?:minced|ground) beef\b")
FAT = re.compile(r"(?:max|maks)\s*(\d+)")
TIPS = re.compile(
    r"(?:hvide )?(?:asparges(?: ?snit(?:ter)?| i snitter|stykker)|apargessnitter|snitte\S* (?:hvide )?asparges)(?: på (?:dåse|glas))?"
)
MONSTER = re.compile(
    r"monster|hvid monster|white monster|monster (?:energy|ultra|white|hvid|energi|energidrik)|monster (?:ultra )?(?:white|hvid|vice guava)"
)
CONCENTRATE = re.compile(r"soda ?stream|soda mix|sirup|koncentrat")
FACTORS = {"kg": 1000, "g": 1, "gr": 1, "ml": 1, "cl": 10, "dl": 100}
CODE = re.compile(r"(?:\d{8}|\d{12,14})")
CONTAINER = re.compile(r"\b(?:på )?(dåser?|flasker?|cans?|bottles?)\b")
DRINK = re.compile(
    r"\b(?:pepsi(?:max)?|cola|monster|red bull|faxe kondi|energidrikke?|energidrik|øl|pilsner|ipa|carlsberg|tuborg)\b"
)
PIECE_ML = {300, 568} | {ml for brand in BRANDS.values() for ml in brand["volumes"]}


def normalize(text):
    return fold(
        re.sub(r"\bhk\.?\s", "hakket ", text.casefold()).replace(
            "asparges snitter", "aspargessnitter"
        )
    )


def key(row, *, search=False):
    text = " ".join(
        row.get(k) or "" for k in ("name", "aliases", "flavour", "form", "productName")
    )
    return normalize(unaccent(text) if search else text)


@dataclass(frozen=True)
class Search:
    q: str
    words: tuple[str, ...]
    kinds: tuple[str, ...]
    exclude_mix: bool
    code: str | None
    qty: float
    unit: str
    count: int
    max_fat: int
    form: str = ""
    zero_only: bool = False
    container: str = ""

    def accepts(self, row, text, *, for_list=False):
        if self.kinds and row.get("kind") not in self.kinds:
            return False
        if self.form and row.get("form") != self.form:
            return False
        if self.zero_only and row.get("abv") != 0:
            return False
        if self.container and row.get("container") != self.container:
            return False
        if self.qty and (
            row.get("sizeConflict")
            or self.unit != row["unit"]
            or abs(self.qty - row["qty"]) > 0.001
        ):
            return False
        if (
            self.count
            and (row.get("pieces") or row.get("packCount") or 1) != self.count
        ):
            return False
        if self.max_fat and (not row.get("fatMax") or row["fatMax"] > self.max_fat):
            return False
        if self.exclude_mix and row.get("kind") == "concentrate":
            return False
        if self.code:
            return True
        # Browsing the onion category includes related varieties. Don't
        # automatically price an ordinary onion as a bunch of spring onions.
        if (
            for_list
            and "onion" in self.kinds
            and self.q in ("", "øko")
            and ONION_VARIETY.search(text)
        ):
            return False
        # A substring match would include usaltet for saltet and
        # hele kyllingelår for a whole chicken.
        if "butter" in self.kinds:
            salt = {"saltet", "usaltet"}
            wanted = salt.intersection(self.words)
            if wanted and wanted != salt.intersection(text.split()):
                return False
        if "chicken" in self.kinds and "hel" in self.words:
            tokens = text.split()
            if "hel" not in tokens or not any(w.endswith("kylling") for w in tokens):
                return False
        return all(w in text for w in self.words)

    def score(self, row, text):
        if self.code:
            return 0 if self.code in (c.zfill(14) for c in row["codes"]) else 4
        if (
            not self.q
            or row.get("family") == self.q
            or (self.q == "monster" and row.get("family") == "monster ultra white")
        ):
            return 0
        if text.startswith(self.q):
            return 1
        return 2 if " " + self.q + " " in text else 3


def parse(text: str, max_fat: int = 0):
    raw = text.strip().casefold()
    size = SIZE.search(raw)
    pack = PACK.search(raw) or DRINK_COUNT.match(raw)
    count = int(pack[1]) if pack else (int(size[1]) if size and size[1] else 0)
    qty = 0.0
    unit = ""
    if size:
        unit = "g" if size[3] in ("kg", "gr", "g") else "ml"
        qty = (
            float(size[2].replace(",", "."))
            * int(size[1] or "1")
            * FACTORS.get(size[3], 1000)
        )
    q = re.sub(
        r"\bpepsimax\b",
        "pepsi max",
        normalize(PACK.sub(" ", SIZE.sub(" ", DRINK_COUNT.sub(" ", unaccent(raw))))),
    )
    q = TERMS.get(q, q)
    if q in ("minced meat", "ground meat"):
        q = "hakket kød"
    q = re.sub(r"\b(?:coke|cocacola)\b", "coca cola", q)
    q = re.sub(r"\bredbull\b", "red bull", q)
    q = re.sub(r"\bfaxekondi\b", "faxe kondi", q)
    container = ""
    # Read the original phrase because PACK consumes "24 dåser".
    if DRINK.search(q):
        if wanted := CONTAINER.search(raw):
            container = "can" if wanted[1].startswith(("dåse", "can")) else "bottle"
            q = " ".join(CONTAINER.sub(" ", q).split())
        # "8 Red Bull 250 ml" describes individual cans. "24-pak 7,92 l"
        # states a total. A count in "8 x 250 ml" is already applied.
        if (
            count
            and size
            and not size[1]
            and unit == "ml"
            and (container or qty in PIECE_ML)
        ):
            qty *= count
    kinds: tuple[str, ...] = ()
    form = ""
    zero_only = False
    if BEEF.search(q):
        kinds = ("beef",)
        if lim := FAT.search(q):
            max_fat = min(max_fat or 100, int(lim[1]))
        q = fold(FAT.sub(" ", BEEF.sub(r" \1 ", q)))
    elif TIPS.fullmatch(q):
        kinds = ("asparagus-tips",)
        q = ""
    elif q in ("asparges på dåse", "asparges på glas", "canned asparagus"):
        kinds = ("asparagus-tips", "asparagus")
        q = ""
    elif soft := RULES["queries"].get(q):
        kind, q = soft
        kinds = tuple(RULES["groups"].get(kind, [kind]))
    elif q in ("kaffe", "smør"):
        kinds = {
            "kaffe": ("coffee",),
            "smør": ("butter",),
        }[q]
        q = ""
    elif drink := DRINKS.get(" ".join(ORGANIC.sub("", q).split())):
        kinds = (drink[0],)
        form = drink[1]
        zero_only = len(drink) == 3 and drink[2]
        q = "øko" if ORGANIC.search(q) else ""
    elif hint := staple(q):
        kinds = (hint[0],)
        q = hint[1]
    elif MONSTER.fullmatch(q):
        kinds = ("monster",)
        q = fold(
            re.sub(r"\b(?:energy|energi(?:drik)?)\b", " ", q.replace("hvid", "white"))
        )
    elif "pepsi max" in q and not CONCENTRATE.search(q):
        kinds = ("pepsi-max",)
        q = fold(re.sub(r"\b(?:cola|sodavand)\b", " ", q))
    if not kinds and not q:
        return None
    words = tuple(sorted(q.split(), key=len, reverse=True))
    exclude_mix = bool(
        re.search(r"\b(?:pepsi|cola)\b", q) and not CONCENTRATE.search(q)
    )
    return Search(
        q,
        words,
        kinds,
        exclude_mix,
        q.zfill(14) if CODE.fullmatch(q) else None,
        qty,
        unit,
        count,
        max_fat,
        form,
        zero_only,
        container,
    )
