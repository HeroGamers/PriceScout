"""Conservative title hints for Danish front pages without department IDs."""

import re

# Reject ambiguous merchandise before considering food words, e.g. a coffee machine.
NONFOOD = re.compile(
    r"\b(?:tv|fjernsyn|smartphone|tablet|laptop|computer|skærm|headset|højttaler|"
    r"legetøj|gavekort|t-shirt|plakat|krus|service|sæbe|shampoo|duftlys|vaskemiddel)\b|"
    r"(?:maskine|automat|koger|kværn|blender|mixer|varmer|tilbehør|udstyr|holder|skål|vinglas|kaffekop|kaffefilter|køleskab)\b"
)
FOOD = re.compile(
    r"(?:mælk|yoghurt|skyr|smør|flødeost|skæreost|revet ost|fløde|kaffe|sodavand|juice|øl|saftevand|energidrik|"
    r"rugbrød|franskbrød|boller|hvedemel|gryn|kød|mørbrad|kylling|pølser?|laks|torsk|"
    r"chokolade|slikpose|flødeis|ispinde|isvafler|kage(?:top)?|tomater|kartofler|"
    r"gulerødder|æbler|bananer)\b|"
    r"\b(?:æg|ost|mel|creme fraiche|brød|ris|pasta|pommes frites|chips|is|vand|vin|rødvin|hvidvin|"
    r"prosecco|appassimento|gin|vodka|whisky|rom|cola|pepsi|faxe kondi|cocio|cult shaker|"
    r"ready to drink)\b"
)


def domain(title: str) -> str | None:
    text = title.casefold()
    if not NONFOOD.search(text) and FOOD.search(text):
        return "groceries"
    return None
