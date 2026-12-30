"""Operator-owned rules keyed by the complete collector ID."""

import tomllib
from pathlib import Path


def valid_groups(groups):
    return (
        isinstance(groups, list)
        and bool(groups)
        and all(isinstance(g, str) and g and g.strip() == g for g in groups)
    )


def read_policy(path: Path) -> dict:
    with path.open("rb") as stream:
        config = tomllib.load(stream)
    rules = config.get("collectors")
    if set(config) != {"collectors"} or not isinstance(rules, dict):
        raise ValueError("Expected [collectors] configuration")
    for key, rule in rules.items():
        if (
            not isinstance(rule, dict)
            or not rule
            or rule.keys() - {"groups", "disabled", "replace"}
            or any(
                type(rule.get(k, False)) is not bool for k in ("disabled", "replace")
            )
            or ("groups" in rule and not valid_groups(rule["groups"]))
            or (rule.get("disabled") and rule.get("replace"))
        ):
            raise ValueError(f"Invalid policy for {key}")
    return rules
