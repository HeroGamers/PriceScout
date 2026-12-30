"""Keep restricted collectors out of public snapshots, history and CDN files."""

import gzip
import hashlib
import json
import os
from contextvars import ContextVar
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

from pricescout_collectors.cache import save
from pricescout_collectors.policy import read_policy

import snapshot

scope: ContextVar[tuple[int, tuple[str, ...]] | None] = ContextVar(
    "visible_collectors", default=None
)


def policy(root: Path):
    path = root / "collectors.toml"
    if configured := os.getenv("PRICESCOUT_POLICY_FILE"):
        if path.exists() and path.resolve() != Path(configured).resolve():
            raise ValueError(
                "Choose either collectors.toml or declarative collector rules"
            )
        return read_policy(Path(configured))
    if path.exists():
        return read_policy(path)
    if (root / "restricted.json").exists():
        raise ValueError(
            "Restore collectors.toml or explicitly reset with [collectors]"
        )
    return {}


def publish(path, rules, restricted):
    sidecar = path.parent / "restricted.json"
    if rules or sidecar.exists():
        save(
            sidecar,
            {"version": path.stat().st_mtime_ns, "rules": rules, "sources": restricted},
        )


@lru_cache(maxsize=1)
def _load(path, version):
    data = json.loads((path.parent / "restricted.json").read_bytes())
    if data["version"] != version:
        raise ValueError("Unpaired collector generation")
    return data


def allowed(path, groups):
    rules = policy(path.parent)
    if not rules and not (path.parent / "restricted.json").exists():
        return None
    data = _load(path, path.stat().st_mtime_ns)
    if rules != data["rules"]:
        raise ValueError("Rebuild catalogue after changing collector policy")
    keys = tuple(
        sorted(
            key for key in data["sources"] if groups.intersection(rules[key]["groups"])
        )
    )

    return (data["version"], keys) if keys else None


def extend(data, path, version, keys):
    sources = _load(path, version)["sources"]
    for key in keys:
        source = sources[key]
        for original in source["items"]:
            row = original.copy()
            shop = row["store"]
            data["stores"][shop] = source["label"]
            data["dates"][shop] = max(data["dates"].get(shop, ""), row["sourceDay"])
            data["items"].append(row)


def version(path):
    generation = path.stat().st_mtime_ns
    visible = scope.get()
    if visible and visible[0] != generation:
        from fastapi import HTTPException

        raise HTTPException(503, "Catalogue changed, retry")
    return generation


def tag(visible, compact):
    return (
        '"' + hashlib.sha256(json.dumps([visible, compact]).encode()).hexdigest() + '"'
    )


_export_lock = Lock()


def export(path, visible, compact):
    # A full raw snapshot can take hundreds of MB to decode. Coalesce cold
    # requests so concurrent tabs never build several copies at once.
    with _export_lock:
        return _export(path, visible, compact)


@lru_cache(maxsize=3)
def _export(path, visible, compact):
    with gzip.open(path, "rb") as stream:
        data = json.load(stream)
    version(path)
    extend(data, path, *visible)
    with TemporaryDirectory() as directory:
        target = Path(directory) / "catalog.gz"
        if compact:
            snapshot.write_mobile(target, data)
        else:
            snapshot.write_json(target, data)
        return target.read_bytes()
