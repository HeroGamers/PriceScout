"""Test Danish category queries across saved REMA search and Daglige Priser files."""
import argparse
import json
import re
from datetime import datetime
from zoneinfo import ZoneInfo
from difflib import get_close_matches
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from check_history import listings

# Deliberately narrow rules for Danish product names in this experiment.
MINCE = re.compile(r"\b(?:hk\.?|hakket)\s+(?:økologisk\s+)?(?:okse(?:kød)?|kødkvæg)\b")
MIX = re.compile(r"gris|svin|kalv|grønt|grønsag|grøntsag|plante|ærteprotein|bønne|tilsat|krydret|burger|bøffer")
FAT = re.compile(r"(\d+)\s*[-–]\s*(\d+)\s*%")
WEIGHT = re.compile(r"\b(\d+(?:[.,]\d+)?)\s*(kg|gr|g)\b")


ALIASES = {
    "hakket oksekød": "beef", "hk okse": "beef", "hk oksekød": "beef",
    "oksefars": "beef", "aspargessnitter": "pieces", "asparges snitter": "pieces",
    "snittet asparges": "pieces", "snittede asparges": "pieces",
    "asparges på dåse": "preserved", "dåseasparges": "preserved",
    "asparges i lage": "preserved",
}


def resolve(query):
    key = " ".join(query.casefold().replace(".", "").split())
    if key not in ALIASES:
        guesses = get_close_matches(key, ALIASES, n=2, cutoff=0.83)
        if not guesses or len({ALIASES[x] for x in guesses}) > 1:
            raise ValueError("No clear category match")
        key = guesses[0]
        print("Interpreted as", key)
    return ALIASES[key]


def asparagus(name, category):
    text = name.casefold()
    if re.search(r"kartof|broccoli|suppe|sauce|høns|tartelet|rejer|bundt", text):
        return None
    pieces = re.search(r"asparges\s*snitter|snittede? asparges|snittet asparges", text)
    whole = re.search(r"hele (?:hvide )?asparges|kongeasparges", text)
    if pieces and whole:
        return "conflicting cut"
    if pieces:
        return "pieces"
    if whole or ("asparges" in text and category == "Konserves & survarer"):
        return "other preserved candidate"
    return None


def beef(name, declaration=""):
    text = name.casefold()
    if not MINCE.search(text) or MIX.search(text + " " + declaration.casefold()):
        return None
    match = FAT.search(text)
    return match.groups() if match else ("?", "?")


def offers(data, day):
    if "stores" in data:
        for chain, sku, name, missing, history in listings(data):
            if missing or not history:
                continue
            changed, price, grams, unit = history[0]
            if unit == "g" and changed <= day.replace("-", ""):
                yield chain, sku, name, "", price, grams, "latest list", None
    else:
        for item in data["data"]:
            if item["category"]["name"] not in ("Hakket kød", "Konserves & survarer"):
                continue
            name = item["name"] + " " + item["underline"]
            for row in item["prices"]:
                if (row["compare_unit"] == "kg" and row["starting_at"][:10] <= day
                        <= row["ending_at"][:10] and row["compare_unit_price"]):
                    scope = "limited range" if not item["is_available_in_all_stores"] else "catalogue"
                    yield ("rema1000", item["id"], name, item["declaration"] or "",
                           row["price"], None, scope, item["category"]["name"])


def rank(files, day, group, max_fat=None):
    results = []
    for path in files:
        for chain, sku, name, declaration, price, grams, scope, category in offers(
                json.loads(path.read_bytes()), day):
            if not price or price < 0:
                continue
            if group == "beef":
                fat = beef(name, declaration)
                if not fat or (max_fat is not None and
                               (fat[1] == "?" or int(fat[1]) > max_fat)):
                    continue
            else:
                cut = asparagus(name, category)
                if cut == "conflicting cut":
                    print("Review cut", chain, sku, name)
                    continue
                if not cut or (group == "pieces" and cut != "pieces"):
                    continue
                scope += ", " + cut
            weights = {Decimal(n.replace(",", ".")) * (1000 if unit == "kg" else 1)
                       for n, unit in WEIGHT.findall(name.casefold())}
            if grams is not None:
                weights.add(Decimal(str(grams)))
            if len(weights) != 1 or min(weights) <= 0:
                print("Review weight", chain, sku, name)
                continue
            weight = weights.pop()
            cost = Decimal(str(price))
            results.append((cost * 1000 / weight, chain, str(sku), weight, cost, name, scope))
    return sorted(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--max-fat", type=int)
    args = parser.parse_args()
    try:
        group = resolve(args.query)
    except ValueError as exc:
        parser.error(str(exc))
    if group != "beef":
        if args.max_fat is not None:
            parser.error("--max-fat only applies to minced beef")
        print("Candidate order by listed weight. Container and drained weight unverified.")
    for rate, chain, sku, grams, cost, name, scope in rank(
            args.files, datetime.now(ZoneInfo("Europe/Copenhagen")).date().isoformat(), group, args.max_fat):
        rounded = rate.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        print(f"{rounded:>6} DKK/kg  {grams:>4} g  {cost:>6.2f} DKK  {chain} {sku}  {name} [{scope}]")
