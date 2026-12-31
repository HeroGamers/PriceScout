"""Private, expiring opt-in shopping state. Never exported with the catalogue."""

import hashlib
import logging
import re
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

from fastapi import HTTPException, Request

from paths import DATA

DATABASE = DATA / "private" / "shopping.sqlite"


@contextmanager
def session(path: Path | None = None):
    path = path or DATABASE
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=5)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA secure_delete=ON")
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db


def purge_expired():
    """The public refresh also clears inactive lists when no shopper returns."""
    if not DATABASE.exists():
        return
    try:
        with session() as db:
            now = int(time.time())
            for table in ("alerts", "shopping_lists"):
                if db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                    (table,),
                ).fetchone():
                    db.execute(f"DELETE FROM {table} WHERE expires<=?", (now,))
    except (OSError, sqlite3.Error):
        logging.getLogger(__name__).warning("Could not purge expired shopping data")


def identity(request: Request, origin: str | None):
    """Require a same-origin custom header. Tokens never travel in a URL."""
    base = origin or f"{request.url.scheme}://{request.url.netloc}"
    if request.headers.get("origin", base) != base or request.headers.get(
        "sec-fetch-site", "same-origin"
    ) not in {"same-origin", "none"}:
        raise HTTPException(403, "Cross-origin changes disabled")
    token = request.headers.get("x-pricescout-token", "")
    if not re.fullmatch(r"[a-f0-9]{64}", token):
        raise HTTPException(403, "A device token is required")
    return digest(token)


def digest(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()
