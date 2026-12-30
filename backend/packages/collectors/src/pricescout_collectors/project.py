"""Run a trusted project in its own uv environment across a JSON boundary."""

import hashlib
import json
import os
import subprocess
import tomllib
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import httpx

from .base import Offer


def modules(root: Path) -> list[Path] | None:
    config = root / "pyproject.toml"
    if not config.is_file():
        return None
    document = tomllib.loads(config.read_text(encoding="utf-8"))
    tool = document.get("tool", {})
    if "pricescout" not in tool:
        return None
    settings = tool["pricescout"]
    entries = settings.get("modules") if isinstance(settings, dict) else None
    if not isinstance(entries, list) or not entries:
        raise ValueError(f"{config}: set [tool.pricescout] modules to a non-empty list")
    if not (root / "uv.lock").is_file() or "project" not in document:
        raise ValueError(f"{root}: expected [project] and uv.lock (run uv lock)")
    paths = []
    for entry in entries:
        if not isinstance(entry, str) or not entry.strip() or Path(entry).is_absolute():
            raise ValueError(f"{config}: expected a relative module path")
        path = (root / entry).resolve()
        if not path.is_relative_to(root) or path in paths:
            raise ValueError(f"{config}: invalid or duplicate module path {entry}")
        paths.append(path)
    return paths


def invoke(root: Path, action: str, *, offline=True, **params):
    env = os.environ.copy()
    for key in (
        "VIRTUAL_ENV",
        "UV_PROJECT",
        "UV_WORKING_DIR",
        "UV_PROJECT_ENVIRONMENT",
        "UV_NO_SYNC",
        "UV_FROZEN",
        "PRICESCOUT_COLLECTOR_PATHS",
    ):
        env.pop(key, None)
    # System services may mount the checkout read-only. Keep each project's
    # environment isolated even when two directories have the same basename.
    if cache := env.pop("PRICESCOUT_PLUGIN_ENVS", None):
        key = hashlib.sha256(os.fsencode(root.resolve())).hexdigest()
        env["UV_PROJECT_ENVIRONMENT"] = str(Path(cache) / key)
    else:
        env["UV_PROJECT_ENVIRONMENT"] = str(root / ".venv")
    args = ["uv", "run", "--locked", "--no-dev"]
    if offline:
        args.append("--offline")
    args.extend(["python", "-I", str(Path(__file__).with_name("worker.py").resolve())])
    try:
        job = subprocess.run(
            args,
            cwd=root,
            env=env,
            input=json.dumps({"action": action, **params}),
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            timeout=300,
            check=True,
        )
        return json.loads(job.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise ValueError(
            f"{root}: uv collector {action} failed. Check uv.lock and run uv sync --locked in that project. {exc}"
        ) from exc


@dataclass(frozen=True)
class ProjectCollector:
    root: Path
    id: str
    label: str
    market: str
    retailer: str
    provider: str
    domains: tuple[str, ...]
    channels: tuple[str, ...]
    capabilities: tuple[str, ...]
    timezone: str
    html: bool

    def _read(self, action: str, day: date, **params) -> list[Offer]:
        rows = invoke(self.root, action, source=self.id, day=day.isoformat(), **params)
        for row in rows:
            row["observed"] = date.fromisoformat(row["observed"])
            if row["ends"]:
                row["ends"] = date.fromisoformat(row["ends"])
        return [Offer(**row) for row in rows]

    def cached(self, cache: Path, day: date) -> list[Offer]:
        return self._read("cached", day, cache=str(cache.resolve()))

    def collect(self, client: httpx.Client, cache: Path, day: date) -> list[Offer]:
        return self._read("collect", day, cache=str(cache.resolve()), offline=False)

    def parse(self, html: str, day: date) -> list[Offer]:
        if not self.html:
            raise ValueError("This source does not support HTML fixtures")
        return self._read("parse", day, html=html)


def project_sources(root: Path, offline: bool):
    result = {}
    for meta in invoke(root, "list", offline=offline):
        for key in ("domains", "channels", "capabilities"):
            meta[key] = tuple(meta[key])
        source = ProjectCollector(root=root, **meta)
        result[source.id] = source
    return result
