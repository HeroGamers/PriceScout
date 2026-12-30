"""Explicit, trusted local collector modules. No imports during package startup."""

import os
import re
import sys
from datetime import date
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

from . import COLLECTORS, Collector, Offer
from .project import modules, project_sources


def _load(path: Path):
    entry = path / "__init__.py" if path.is_dir() else path
    if entry.suffix != ".py" or not entry.is_file():
        raise ValueError(f"{path}: expected a Python file or package with __init__.py")
    # Unique package names let different repos use identical folder names and
    # relative imports without putting either checkout on the global sys.path.
    name = f"_pricescout_{uuid4().hex}"
    spec = spec_from_file_location(name, entry)
    if spec is None or spec.loader is None:
        raise ValueError(f"{entry}: cannot load Python module")
    module = module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
        if module.PRICESCOUT_API != 1:
            raise ValueError("expected PRICESCOUT_API = 1")
        sources = module.COLLECTORS
        if not isinstance(sources, dict) or not sources:
            raise ValueError("expected a non-empty COLLECTORS dictionary")
        for key, source in sources.items():
            if (
                key != source.id
                or key != f"{source.market.lower()}.{source.retailer}"
                or not re.fullmatch(r"[a-z]{2}\.[a-z0-9][a-z0-9_-]*", key)
            ):
                raise ValueError(f"invalid collector ID {key!r}")
            if (
                source.market != source.market.upper()
                or not source.label.strip()
                or not source.provider.strip()
            ):
                raise ValueError(f"{key}: expected market, label and provider")
            for tags in (source.domains, source.channels, source.capabilities):
                if (
                    not isinstance(tags, tuple)
                    or not tags
                    or not all(isinstance(t, str) and t.strip() for t in tags)
                ):
                    raise ValueError(
                        f"{key}: expected non-empty tuples of metadata tags"
                    )
            ZoneInfo(source.timezone)
            if not callable(source.cached) or not callable(source.collect):
                raise TypeError(f"{key}: expected cached and collect methods")
        return sources
    except Exception as exc:
        for key in list(sys.modules):
            if key == name or key.startswith(name + "."):
                sys.modules.pop(key, None)
        raise ValueError(f"{entry}: {exc}") from exc


def registry(
    *, offline: bool = True, rules: dict | None = None
) -> dict[str, Collector]:
    """Load once per CLI or catalogue run, with explicit built-in replacements."""
    result = COLLECTORS.copy()
    configured = os.environ.get("PRICESCOUT_COLLECTOR_PATHS")
    rules = rules or {}
    replacements = {key for key, rule in rules.items() if rule.get("replace")}
    if replacements - COLLECTORS.keys():
        raise ValueError("Only built-in collectors can be replaced")
    for raw in configured.split(os.pathsep) if configured is not None else ():
        if not raw.strip():
            raise ValueError("Empty entry in PRICESCOUT_COLLECTOR_PATHS")
        path = Path(raw).expanduser().resolve()
        sources = project_sources(path, offline) if modules(path) else _load(path)
        conflicts = result.keys() & sources.keys()
        if conflicts - replacements:
            raise ValueError(f"{path}: duplicate collectors {sorted(conflicts)}")
        replacements -= conflicts
        result.update(sources)
    if replacements:
        raise ValueError(f"Missing replacements: {sorted(replacements)}")
    if unknown := rules.keys() - result.keys():
        raise ValueError(f"Unknown collector policies: {sorted(unknown)}")
    return {
        key: c for key, c in result.items() if not rules.get(key, {}).get("disabled")
    }


def cache_for(source: Collector, root: Path) -> Path:
    return root if COLLECTORS.get(source.id) is source else root / "plugins" / source.id


def validate(source: Collector, rows: list[Offer], day: date):
    if COLLECTORS.get(source.id) is source:
        return rows
    seen = set()
    for row in rows:
        if (
            not isinstance(row, Offer)
            or row.store != source.retailer
            or (
                row.domain not in source.domains
                and not (source.id in COLLECTORS and row.domain is None)
            )
            or row.observed > day
            or (row.ends and row.ends < day)
            or row.id in seen
        ):
            raise ValueError(
                f"{source.id}: invalid store, domain, date or duplicate offer"
            )
        seen.add(row.id)
    return rows
