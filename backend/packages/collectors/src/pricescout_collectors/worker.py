"""Private subprocess entry point for collector projects."""

import json
import sys
from contextlib import redirect_stdout
from dataclasses import asdict
from datetime import date
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def run(request):
    # Expose only the collector SDK checkout, never the backend environment.
    spec = spec_from_file_location(
        "pricescout_collectors", Path(__file__).with_name("__init__.py")
    )
    if spec is None or spec.loader is None:
        raise ImportError("Cannot load PriceScout collector SDK")
    sdk = module_from_spec(spec)
    sys.modules[spec.name] = sdk
    spec.loader.exec_module(sdk)
    import httpx

    from pricescout_collectors import HtmlOffers
    from pricescout_collectors.plugins import _load, validate
    from pricescout_collectors.project import modules

    paths = modules(Path.cwd())
    if not paths:
        raise ValueError("Missing collector project configuration")
    sources = {}
    for path in paths:
        entries = _load(path)
        conflicts = sources.keys() & entries.keys()
        if conflicts:
            raise ValueError(f"{path}: duplicate collectors {sorted(conflicts)}")
        sources.update(entries)
    action = request["action"]
    if action == "list":
        fields = (
            "id",
            "market",
            "retailer",
            "provider",
            "domains",
            "channels",
            "capabilities",
            "timezone",
            "label",
        )
        return [
            {
                **{key: getattr(c, key) for key in fields},
                "html": isinstance(c, HtmlOffers),
            }
            for c in sources.values()
        ]
    source = sources[request["source"]]
    day = date.fromisoformat(request["day"])
    if action == "collect":
        with httpx.Client(timeout=60, follow_redirects=True) as client:
            offers = source.collect(client, Path(request["cache"]), day)
    elif action == "cached":
        offers = source.cached(Path(request["cache"]), day)
    elif action == "parse" and isinstance(source, HtmlOffers):
        offers = source.parse(request["html"], day)
    else:
        raise ValueError(f"Unknown collector operation {action}")
    return [asdict(row) for row in validate(source, offers, day)]


if __name__ == "__main__":
    with redirect_stdout(sys.stderr):
        result = run(json.load(sys.stdin))
    print(json.dumps(result, default=str))
