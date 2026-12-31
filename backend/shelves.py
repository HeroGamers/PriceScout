"""Shared shelf and label rules for the Danish catalogue and both MCP transports."""

import json
import re
from typing import Annotated

from pydantic import Field

from paths import SHARED

RULES = json.loads((SHARED / "dk-shelves.json").read_text())
DEPARTMENTS = RULES["departments"]
LABELS = RULES["labels"]
RETAILER_LABELS = {label["retailer"]: key for key, label in LABELS.items()}
Department = Annotated[str, Field(pattern="^(?:|" + "|".join(DEPARTMENTS) + ")$")]
Label = Annotated[str, Field(pattern="^(?:|" + "|".join(LABELS) + ")$")]


def words(text):
    return re.sub(
        "[^a-z0-9æøåéü]+", " ", (text or "").lower().replace("&", " og ")
    ).strip()


def retailer_labels(labels):
    return sorted(
        {
            RETAILER_LABELS[item["name"]]
            for item in labels or []
            if isinstance(item, dict)
            and isinstance(item.get("name"), str)
            and item["name"] in RETAILER_LABELS
        }
    )


def label_evidence(row, label):
    if any(row.get(k) for k in ("groupOffer", "variants", "variantConflict")):
        return None
    name = " " + words(row.get("name")) + " "
    if re.search(r" (?:eller|or|ikke|non|konventionel|konventionelle) ", name):
        return None
    if label in row.get("badges", ()):
        return "retailer"
    if any(
        f" {term} " in name and f" uden {term} " not in name
        for term in LABELS[label]["terms"]
    ):
        return "name"
    return None


def in_department(row, department):
    rules = DEPARTMENTS[department]
    if department == "frozen" and row.get("frozen"):
        return True
    if row.get("kind") in rules["kinds"]:
        return True
    category = words(row.get("category"))
    if category in rules["categories"]:
        return True
    # Prefer the classified product over a name that happens to mention a flavour.
    if row.get("kind") and department != "frozen":
        return False
    name = re.sub(
        r"^(?:(?:øko|økologisk|økologiske|dansk|danske|frisk|friske) )+",
        "",
        words(row.get("name")),
    )
    return any(name == term or name.startswith(term + " ") for term in rules["names"])


def select(rows, department="", label=""):
    if not department and not label:
        return rows
    result = []
    for row in rows:
        if department and not in_department(row, department):
            continue
        if label:
            evidence = label_evidence(row, label)
            if not evidence:
                continue
            row = {**row, "label_evidence": {label: evidence}}
        result.append(row)
    return result
