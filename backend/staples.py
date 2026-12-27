"""Conservative ingredient hints for Danish shopping queries.

Only whole-category searches use these hints. Keep the unaltered seller label
and code evidence separate from category membership.
"""

import re

PET = re.compile(
    r"hund|tørfoder|vådfoder|dyremad|tygge|kæledyr|katte|\b(?:kat|killing|hvalp|pet|junior|adult|whiskas|best friend|brit|royal canin|cesar|felix|pedigree|gourmet gold|sheba|dog|cat|snacks|treats|snack|dogman)\b"
)
EGGS = re.compile(r"\b(?:skrabe|frilands|land|hønse|brunch)?æg\b")
RICE = re.compile(
    r"\b(?:jasmin|basmatis?|grød|parboiled|fuldkorns?|sushi|risotto|vild|brun|langkornet)?ris\b"
    r"|\b(?:jasmine?|basmati|thai|glutinous|sushi|scented|fragrant|cargo|red|white|brown|black|long grain|short grain|sweet|sticky|parboiled) rice\b"
    r"|\b(?:nishiki rice|rice musenmai)\b"
)
NOODLES = re.compile(r"nud(?:ler|el)\b|noodles?\b|\b(?:rice vermicelli|rice sticks)\b")
COCONUT = re.compile(r"\b(?:kokos ?mælk|coconut milk)\b")
SOY = re.compile(r"\b(?:so(?:ja|ya|y) ?(?:sauce|sovs)|tamari)\b")
PASTA = re.compile(
    r"\b(?:fuldkorns?)?(?:pasta|penne|fusilli|spaghetti|makaroni|farfalle|linguine|tagliatelle|fettuccine|rigatoni|pastaskruer)\b"
)
MILK = re.compile(r"\b(?:(mini|let|sød|skummet|skole|gård) ?)?mælk\b")
FRESH = [
    ("pear", re.compile(r"\b(?:conference|clara|lucas)?pærer?\b")),
    ("avocado", re.compile(r"\bavocado(?:er|s)?\b")),
    ("banana", re.compile(r"\b(?:baby)?banan(?:er)?\b")),
    ("apple", re.compile(r"\b(?:mad|spise|danske|gala|rød|røde)?æbler?\b")),
    ("potato", re.compile(r"\b(?:bage|små|salat|asparges|pille)?kartof(?:fel|ler)\b")),
    ("carrot", re.compile(r"\b(?:snack|mini|baby)?guler(?:od|ødder)\b")),
    ("cucumber", re.compile(r"\b(?:salat|mini|skole|snack)?agurk(?:er)?\b")),
    (
        "onion",
        re.compile(
            r"\b(?:rød|røde|skalotte|zittauer|salat|gule|almindelige|forårs)?løg\b"
        ),
    ),
    (
        "tomato",
        re.compile(
            r"\b(?:cherry|cocktail|blomme|snack|bøf|dadd?el|mini|klasse|kvist|mix|piccolo|sol|busk|cherryblomme)?tomat(?:er)?\b"
        ),
    ),
]
PRODUCE = re.compile("pære|avocado|banan|æble|kartof|guler|agurk|løg|tomat")
# Restrict produce to the main product label and recognised qualifiers.
# "Makrel i tomat" and "yoghurt med banan" both contain a whole fruit name.
QUALIFIERS = frozenset(
    """
    dansk danske udenlandske frisk friske store små mini ekstra fine moden modne kl
    klasse sorteret håndsorterede øko økologisk økologiske biodynamisk organic danmark
    holland italien tyskland spanien polen coop änglamark nglamark salling princip
    budget gb gestus omhu gram slot irma øgo føtex netto rema first price grøn balance
    lidl madværket vejes vej selv løs løse løssalg bundt bak bakke bk bundter net pose
    poser plast i på pr pak pakke stk st pk kg gr g x a á à mm str frugt grønt gul gule
    grønne rød røde hvide fra dk stor almindelige rund runde
    """.split()  # noqa: SIM905
)
CULTIVARS = {
    "pear": "conference clara frijs lucas williams abate forelle danske madspild",
    "avocado": "hass apeel spiseklar spiseklare spisemoden spisemodne formodn formodnet formodnede ready to eat",
    "banana": "fairtrade bananbundt bandarole banderole klase grønne chiquita",
    "apple": "pink lady royal gala fuji granny smith belle de boskoop belle boskop cosmic crisp jazz elstar ingrid marie gråsten discovery braeburn cox orange envy aroma kanzi golden delicious jonagold jonagored æblepose rød gråsten",
    "potato": "bage små nye nemme hurtige samsø vildmose faste asparges heldige lammefjord vaskede vasket til mos land",
    "carrot": "lammefjord snack farvede bundt top skole",
    "cucumber": "skole snack",
    "onion": "zittauer røde gule skalotte salat",
    "tomato": "cherry blomme cocktail stilk gren mix farvede trio dadel snack plum perle red pearl gule søde",
}
DETAILS = {kind: set(names.split()) for kind, names in CULTIVARS.items()}


def label_words(row):
    parts = row["name"].split(" · ")
    # Daglige Priser records for these shops begin with a brand.
    pos = (
        1
        if len(parts) > 1
        and not row.get("source")
        and row["store"] in {"fotex", "netto", "bilkatogo"}
        else 0
    )
    return re.findall(r"[a-zæøåä]+", parts[pos].casefold())


def fresh_produce(row, text):
    if re.search(r"smoothie|grød|babymad|frugtmos|yoghurt|lyspære|\bled\b", text):
        return
    words = label_words(row)
    for kind, pattern in FRESH:
        if not any(pattern.fullmatch(word) for word in words):
            continue
        if not all(
            pattern.fullmatch(word) or word in QUALIFIERS or word in DETAILS[kind]
            for word in words
        ):
            return
        row["kind"] = kind
        if kind in {"apple", "banana", "cucumber", "pear", "avocado"}:
            piece_count(row, minimum=1)
        if "vej selv" in text:
            row["variableWeight"] = True
        return


def sugar(row):
    words = label_words(row)
    if ("sukker" in words or "rørsukker" in words) and all(
        word in QUALIFIERS
        or word
        in {
            "sukker",
            "rørsukker",
            "hvidt",
            "hvid",
            "dansukker",
            "belbake",
            "sukkerfabrikken",
            "fairtrade",
            "discount",
            "raffineret",
            "lyst",
            "lys",
            "uraffineret",
        }
        for word in words
    ):
        row.update(
            kind="sugar", form="Rørsukker" if "rørsukker" in words else "Hvidt sukker"
        )


def piece_count(row, minimum):
    # Purchase terms, per-piece prices and ranges do not identify pack counts.
    title = re.split(
        r"\b(?:maks|max|højst|pr\.\s*stk|ved køb|herefter|derefter)\b",
        row["name"],
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    amounts = {
        int(v)
        for v in re.findall(
            r"(?<![\d.,-])(\d{1,2})\s*(?:stk|styk|pak|æg|st)\b", title, re.IGNORECASE
        )
    }
    if count := row.get("packCount"):
        amounts.add(count)
    if len(amounts) == 1 and not re.search(
        r"\d\s*[-–/]\s*\d|\beller\b", title, re.IGNORECASE
    ):
        count = amounts.pop()
        if minimum <= count <= 60:
            row["packCount"] = count
            return
    row.pop("packCount", None)


def chicken(row, text):
    if (
        row["unit"] != "g"
        or row["qty"] < 200
        or re.search(
            r"nugget|paneret|bacon|røget|burger|\bmed\b|spyd|sandwich|pøl|på\w*læg|pizza|crisp|tortilla|bidder|godbid|tern i|lasagne|pasta|nudler|suppe|brød|sauce|sovs|karry|frokost|wok|bouillon|salat|gryde|stegt|stegte|fyld|wrap|pat[eé]|tartelet|kebab|fajita|schnitzel|snacks|tørret|skiver|frikadelle|\b(?:m|til|ris|deli|mix|okse|svin|gris|and|lam|ost|æble|grønt|mad|tyggeben)\b",
            text,
        )
    ):
        return
    for pattern, label in (
        (r"kyllingeinderfilet", "Inderfilet"),
        (r"kyllinge(?:bryst|filet)", "Brystfilet"),
        (r"hakket kylling|kyllinge(?:fars|hakkekød)", "Hakket"),
        (r"kyllinge(?:over|under)?lår|(?:over|under)lår af kylling", "Lår"),
        (r"kyllingeving", "Vinger"),
        (r"\b(?:hel|helstegt|land|majs|frilands) ?kylling\b", "Hel"),
    ):
        if re.search(pattern, text):
            row.update(kind="chicken", form=label)
            return
    if (
        row["qty"] >= 900
        and re.search(
            r"\b(?:grill|gård|land|majs|frilands|løgismose|skov|rosé)?kylling\b", text
        )
        and not re.search(
            "filet|overlår|lår|fars|bryst|wings|stykker|tern|strimler", text
        )
    ):
        row.update(kind="chicken", form="Hel")


def classify_staple(row, text):
    if row.get("kind") or PET.search(text):
        return
    if row["unit"] == "ml":
        if COCONUT.search(text) and not re.search(
            r"\b(?:m|med|til|og|with)\b|drik|suppe|soup|drink|shake|shampoo|sæbe|body|barista|mælkepulver|powder|juice|dessert|iscreme|kokosvand|karry|curry|cream|creme|kondenseret|condensed",
            text,
        ):
            row.update(kind="coconut-milk", form="Kokosmælk")
            return
        if SOY.search(text) and not re.search(
            r"\b(?:til|med|m|og|with)\b|suppe|dressing|bouillon|paste|poke|tonkatsu|teriyaki|ponzu|gyoza|marinade|wok|chili|ketjap|kecap|peanut|dumpling|nudler|noodle",
            text,
        ):
            row.update(kind="soy-sauce", form="Sojasauce")
            return
    if (
        row["unit"] == "g"
        and NOODLES.search(text)
        and not re.search(
            r"\b(?:(?:med|m|til) \w*nudler|with (?:rice )?noodles|nudelret|salat|wokret|færdigret|forårsruller|bouillon|suppebase|broth|sauce|krydderiblanding|wonton|stegte nudler)\b|nudelsalat|fryseret|krydderipasta",
            text,
        )
    ):
        row["kind"] = "noodles"
        if re.search(r"ris ?nudler|rice (?:noodle|sticks|vermicelli)", text):
            row["form"] = "Risnudler"
        elif "udon" in text:
            row["form"] = "Udon"
        elif "ramen" in text:
            row["form"] = "Ramen"
        elif "instant" in text or "kopnudler" in text:
            row["form"] = "Instant"
        return
    if "sukker" in text and row["unit"] == "g":
        sugar(row)
        if row.get("kind"):
            return
    if "mælk" in text and row["unit"] == "ml" and (milk := MILK.search(text)):
        if not re.search(
            "protein|choko|kakao|grød|jordbær|havre|mandel|rismælk|banan|ferment|surmælk|mælkedrik|vanilje|mælkebøtte|shake|kaffe|dessert|cacao|kefir|frugt|kokos|soja|yoghurt|modermælk|erstatning|sæbe|wash|lotion|shampoo|hår|honning|ice cream|iskrem",
            text,
        ):
            row.update(kind="milk", form=milk[0].replace(" ", "").capitalize())
        return
    if "kylling" in text:
        chicken(row, text)
        return
    if (
        "æg" in text
        and EGGS.search(text)
        and row["unit"] != "ml"
        and re.search(
            r"skrabeæg|frilands ?æg|brunch ?æg|hønseæg|øko(?:logiske)? æg|danæg|dava|^(?:danske |friske )?æg\b",
            text,
        )
        and not re.search(
            r"vagtel|ægge(?:hvide|blomme|pulver)|kogt|pasteur|salat|rejer|karry|frokost|brød|sandwich|\buden\b|pasta|pølse|nougat|chokolade",
            text,
        )
    ):
        row["kind"] = "egg"
        if "øko" in text:
            row["form"] = "Økologiske"
        elif "friland" in text:
            row["form"] = "Frilandsæg"
        elif "skrabe" in text:
            row["form"] = "Skrabeæg"
        piece_count(row, minimum=2)
        return
    if row["unit"] == "g" and row["qty"] >= 250 and RICE.search(text):
        if not re.search(
            r"noodle|flour|sticks|vermicelli|paper|vinegar|cookies|biscuits|cakes?|crack|bread|porridge|krisp|crispy|protein|broccoli|fried|powder|pasta|rismel|\b(?:with|mel|pulver|curry|tea|wine|beer|soup|bites|bar|tuna|chips|kiks|instant|fusilli|mælk|salmon|beef|duck|pork|miso|macaroni|spaghetti|shirataki|koji)\b|"
            r"\b(?:m|med|til|og|i sovs|nudler|grød|boller|frugt|wrap|grønt|kød|and|okse|laks|gris|tun|stegte|stegt|sauce|rulle|grøntsager|krydret|thai curry)\b|kyll|karry|gryde|færdig|suppe|chicken|kage|sovs|ris a l|risnudler|ris sticks|salat|sushi box|bowl|pudding|carne|chili|pølse|svin|dessert|mix med|skål|forår|lamme|deller|kødboller|mandel|panang|fisk|bouillon|biryani|gullasch|risalamande|safran|rice meal|mikro|minutris",
            text,
        ):
            row["kind"] = "rice"
            for word, label in (
                ("basmati", "Basmati"),
                ("jasmin", "Jasmin"),
                ("parboiled", "Parboiled"),
                ("grødris", "Grødris"),
                ("brun", "Brune ris"),
                ("brown", "Brune ris"),
                ("risotto", "Risotto"),
                ("sushi", "Sushi"),
                ("fuldkorn", "Fuldkorn"),
            ):
                if word in text:
                    row["form"] = label
                    break
        return
    if (
        row["unit"] == "g"
        and PASTA.search(text)
        and not re.search(
            r"\b(?:m|med|til|og|færdigret|sov[s]?|salat|ret|børn|mix|sauce|bowl|pesto|kødsovs|bolognese|carbonara|tomat|grønt|suppe|frisk|fyldt|tørret frugt)\b|kyll|ravioli|tortell|baby|gryde|lasagne|ostesauce|carne|ketchup|oliven|salat|chili|spaghettiret|tomatsovs|pølser|bacon|fisk|børne|mandel|proteinbar|smøre|paste|chicken|cacio|arrabbiata|pastaret|færdig|pasta bake|madpakke|porre",
            text,
        )
    ):
        row["kind"] = "pasta"
        return
    if (
        row["unit"] == "g"
        and "havregryn" in text
        and not re.search(
            r"boller|kage|bolle|brød|\bmed\b|kiks|choko|kugler|müsli|knækbrød|grød|bar|yoghurt|pandekage|rosiner|morgenknas",
            text,
        )
    ):
        row.update(
            kind="oats",
            form="Finvalsede"
            if "fin" in text
            else "Grovvalsede"
            if "grov" in text
            else "Havregryn",
        )
        return
    if (
        row["unit"] == "g"
        and "hvedemel" in text
        and not re.search(
            r"boghvede|brød|fuldkornsbol|\bmed\b|pandekag|kiks|kage|blanding", text
        )
    ):
        row["kind"] = "flour"
        return
    if (
        re.search(r"rugbrød\b", text)
        and "rundstyk" not in text
        and not re.search(
            "bolle|boller|haps|chips|snack|blanding|miks|mel|knæk|brødsmuld|crouton|ristet|kiks",
            text,
        )
    ):
        row["kind"] = "rye-bread"
        return
    if row["unit"] == "ml" or not PRODUCE.search(text):
        return
    if (
        "tomater" in text
        and re.search(r"(?:hakkede?|flåede?|passerede?|dåse|konserves|purerede)", text)
        and not re.search(
            r"pasta|suppe|pølse|sauce|kød|tørret|fisk|salat|krydderi|makrel|soltørrede|hummus|tørrede",
            text,
        )
    ):
        row["kind"] = "canned-tomato"
        return
    fresh_produce(row, text)
