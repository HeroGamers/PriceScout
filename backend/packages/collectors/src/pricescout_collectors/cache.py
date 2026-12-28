"""Small atomic writes for source files that are re-read across processes."""

import json
import os
import tempfile
import time
from email.utils import parsedate_to_datetime
from pathlib import Path


def retry_after(response):
    """Keep a host quiet after a refusal, including server-specified delays."""
    now = time.time()
    retry = response.headers.get("Retry-After", "")
    try:
        until = (
            now + int(retry)
            if retry.isdigit()
            else parsedate_to_datetime(retry).timestamp()
        )
    except (ValueError, TypeError, OverflowError, OSError):
        until = now
    minimum = 48 * 3600 if response.status_code in {403, 429} else 3600
    return max(now + minimum, until)


def save(path: Path, payload):
    raw = (
        payload
        if isinstance(payload, str)
        else json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", dir=path.parent, encoding="utf-8", delete=False
    ) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        except OSError:
            tmp.unlink(missing_ok=True)
            raise
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
