"""Publish paired raw and memory-efficient representations of one local snapshot."""

import gzip
import json
import os
from functools import lru_cache
from pathlib import Path


def changes(row):
    if "h" in row:
        return row["h"]
    series = row.get("series")
    if not series:
        return []
    return [[part[:8], int(part[9:])] for part in series.split("|")]


def compact(row):
    series = "|".join(f"{day}:{price}" for day, price in row.get("h", ()))
    item = row.copy()
    item.pop("h", None)
    if series:
        item["series"] = series
    return item


def write_json(path: Path, payload):
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
    path.write_bytes(gzip.compress(raw, compresslevel=5))


def write_mobile(path: Path, data, block_size=320):
    """Keep the compact API valid JSON, with line breaks for incremental reads.

    Every line after the header holds a block of whole listings, followed by
    a comma if more rows follow. The final line closes the array and object.
    """

    def encode(value):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()

    rows = data["items"]
    header = {k: v for k, v in data.items() if k not in {"items", "upcoming"}}
    header.update(
        format="series-v1",
        itemCount=len(rows),
        upcoming=[compact(row) for row in data.get("upcoming", [])],
    )
    with gzip.open(path, "wb", compresslevel=5) as out:
        out.write(encode(header)[:-1] + b',"items":[\n')
        for start in range(0, len(rows), block_size):
            block = [compact(row) for row in rows[start : start + block_size]]
            out.write(encode(block)[1:-1])
            if start + block_size < len(rows):
                out.write(b",")
            out.write(b"\n")
        out.write(b"]}")


def publish(path: Path, data):
    """The full catalogue stays usable while a companion file is being prepared."""
    raw = path.with_suffix(".tmp")
    tiny = path.with_suffix(".mobile.tmp")
    write_json(raw, data)
    write_mobile(tiny, data)
    generation = raw.stat().st_mtime_ns
    os.utime(tiny, ns=(generation, generation))
    tiny.replace(path.with_suffix(".mobile.gz"))
    raw.replace(path)


def lite(path: Path) -> Path:
    companion = path.with_suffix(".mobile.gz")
    try:
        # Fallback also covers older snapshots and a crash between the renames.
        if companion.stat().st_mtime_ns == path.stat().st_mtime_ns:
            return companion
    except FileNotFoundError:
        pass
    return path


@lru_cache(maxsize=1)
def stock_exclusions(path: Path, version: str):
    """Keep /discoveries inexpensive on page load, even before the first search."""
    with gzip.open(lite(path), "rb") as stream:
        header = stream.readline().rstrip()
        if header.endswith(b',"items":['):
            return json.loads(header + b"]}").get("soldOut", {})
        # Older publications and the full export have no separate header.
        return json.loads(header + stream.read()).get("soldOut", {})
