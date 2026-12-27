"""Alternate spellings for discovery only. Keep the identity keys intact."""

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

RULES = json.loads(
    (Path(__file__).resolve().parents[1] / "shared/dk-spellings.json").read_bytes()
)
LETTERS = RULES["letters"]


def unaccent(text):
    if text.isascii():
        return text
    # Keep Danish å distinct so both aa and a remain available.
    decomposed = unicodedata.normalize("NFD", text.casefold()).replace("a\u030a", "å")
    return re.sub(r"[\u0300-\u036f]", "", decomposed)


@lru_cache(maxsize=8192)
def alternatives(text):
    # At most 26 alternate variants, regardless of word length.
    forms = {text}
    for letter, replacements in LETTERS.items():
        if letter in text:
            forms |= {
                s.replace(letter, replacement)
                for s in forms
                for replacement in replacements
            }
    return tuple(sorted(forms - {text}))


def searchable(text):
    if text.isascii():
        return text
    extra = [
        alt
        for token in text.split()
        if not token.isascii()
        for alt in alternatives(token)
    ]
    return " ".join([text, *extra]) if extra else text


def vocabulary(terms):
    names = [*terms, *RULES["terms"]]
    result = {alt: name for name in names for alt in alternatives(name)}
    result.update({name: name for name in names})
    return result
